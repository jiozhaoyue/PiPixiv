"""`pixall` 命令入口（FR-C1）：薄壳零业务，仅调用核心服务。

子命令：version / login / account / pull / rules / db / openapi / serve / status。
"""

from __future__ import annotations

import asyncio

import typer

from pixall import __version__
from pixall.config.loader import load_config

app = typer.Typer(help="PixAll — cross-platform Pixiv ecosystem engine.", no_args_is_help=True)
account_app = typer.Typer(help="账号池管理")
rules_app = typer.Typer(help="规则导入导出")
db_app = typer.Typer(help="数据库迁移管理（Alembic）")
app.add_typer(account_app, name="account")
app.add_typer(rules_app, name="rules")
app.add_typer(db_app, name="db")


@app.callback()
def _root() -> None:
    """强制子命令模式。"""


@app.command()
def version() -> None:
    """打印引擎版本与生效配置摘要。"""
    cfg = load_config()
    typer.echo(f"pixall {__version__}")
    typer.echo(f"storage.backend = {cfg['storage']['backend']}")
    typer.echo(f"risk.profile    = {cfg['risk']['profile']}")


@app.command()
def login(alias: str = typer.Option(..., help="账号别名")) -> None:
    """PKCE 授权流：打印登录 URL → 浏览器登录（含 2FA）→ 粘贴回调 URL → 入库。"""
    import httpx

    from pixall.accounts.oauth import build_authorize_url, exchange_code, extract_code, generate_pkce_pair
    from pixall.accounts.pool import AccountPool
    from pixall.accounts.vault import vault_from_config
    from pixall.storage.engine import build_engine, init_db, make_session_factory

    cfg = load_config()
    vault = vault_from_config(cfg)
    vault.ensure_ready()

    verifier, challenge = generate_pkce_pair()
    typer.echo("1) 在浏览器打开以下 URL 完成登录（支持 2FA）：")
    typer.echo(build_authorize_url(cfg, challenge))
    callback = typer.prompt("2) 登录后粘贴回调 URL（含 code=）")
    code = extract_code(callback)

    async def _exchange():
        async with httpx.AsyncClient() as client:
            return await exchange_code(cfg, code, verifier, client=client)

    token = asyncio.run(_exchange())
    refresh = token.get("refresh_token")
    if not refresh:
        typer.echo("ERROR: token response without refresh_token")
        raise typer.Exit(1)

    engine = build_engine(cfg)
    init_db(engine)
    with make_session_factory(engine)() as s:
        pool = AccountPool(s, vault, cfg)
        view = pool.register(alias, refresh)
        typer.echo(f"OK account id={view.id} alias={view.alias} token={view.token_masked}")


@account_app.command("add")
def account_add(
    alias: str = typer.Option(...),
    refresh_token: str = typer.Option(...),
    platform: str = typer.Option("pixiv"),
) -> None:
    """直接以 refresh_token/session 注册账号（headless）。"""
    from pixall.accounts.pool import AccountPool
    from pixall.accounts.vault import vault_from_config
    from pixall.storage.engine import build_engine, init_db, make_session_factory

    cfg = load_config()
    vault = vault_from_config(cfg)
    vault.ensure_ready()
    engine = build_engine(cfg)
    init_db(engine)
    with make_session_factory(engine)() as s:
        pool = AccountPool(s, vault, cfg)
        view = pool.register(alias, refresh_token, platform=platform)
        typer.echo(f"OK id={view.id} alias={view.alias} token={view.token_masked}")


@account_app.command("list")
def account_list() -> None:
    from pixall.accounts.pool import AccountPool
    from pixall.accounts.vault import vault_from_config
    from pixall.storage.engine import build_engine, init_db, make_session_factory

    cfg = load_config()
    engine = build_engine(cfg)
    init_db(engine)
    with make_session_factory(engine)() as s:
        pool = AccountPool(s, vault_from_config(cfg), cfg)
        for v in pool.list_accounts():
            typer.echo(
                f"{v.id}  {v.platform:8} {v.alias:20} {v.status:8} "
                f"health={v.health_score:.0f} token={v.token_masked}"
            )


@app.command()
def pull(
    platform: str = typer.Option("pixiv"),
    source_type: str = typer.Option(..., help="tag_search/ranking/specific_artist/..."),
    params_json: str = typer.Option("{}", help="来源参数 JSON"),
    account_id: str | None = typer.Option(None, help="私有来源绑定账号 ID"),
    archive_dir: str = typer.Option(".", help="归档根目录"),
    dry_run: bool = typer.Option(False, help="只发现入库，不下载"),
) -> None:
    """委托 JobRunner 执行一次来源发现 + 规则过滤 + 入库 + 并发下载。"""
    import json as _json

    from pixall.download.jobs import JobRunner
    from pixall.server.events import EventBus
    from pixall.storage.engine import build_engine, init_db, make_session_factory
    from pixall.storage.orm import Job

    cfg = load_config()
    params = _json.loads(params_json)
    engine = build_engine(cfg)
    init_db(engine)
    session_factory = make_session_factory(engine)
    with session_factory() as s:
        job = Job(
            job_type="discover",
            source_platform=platform,
            source_type=source_type,
            source_params=params,
            account_id=account_id,
            status="pending",
        )
        s.add(job)
        s.commit()
        job_id = job.id

    runner = JobRunner(cfg, session_factory, EventBus(), archive_dir=archive_dir)
    result = asyncio.run(runner.run(job_id, dry_run=dry_run))
    if "error" in result:
        typer.echo(f"ERROR: {result['error']}")
        raise typer.Exit(1)
    if dry_run:
        typer.echo(
            f"discovered={result['discovered']} queued={result['queued']} vetoed={result['vetoed']}"
        )
    else:
        typer.echo(
            f"queued={result['queued']} vetoed={result['vetoed']} "
            f"downloaded={result['ok']} failed={result['failed']} "
            f"dead={result['dead']} cloud_deleted={result['cloud_deleted']}"
        )


@rules_app.command("export")
def rules_export(fmt: str = typer.Option("json")) -> None:
    from pixall.rules import io as rules_io
    from pixall.storage.engine import build_engine, init_db, make_session_factory

    cfg = load_config()
    engine = build_engine(cfg)
    init_db(engine)
    with make_session_factory(engine)() as s:
        specs = rules_io.all_rules_from_db(s)
        typer.echo(rules_io.export_rules(specs, fmt))


@rules_app.command("import")
def rules_import(path: str = typer.Option(..., help="规则文件路径"), fmt: str = typer.Option("json")) -> None:
    from pathlib import Path

    from pixall.rules import io as rules_io
    from pixall.storage.engine import build_engine, init_db, make_session_factory

    cfg = load_config()
    engine = build_engine(cfg)
    init_db(engine)
    text = Path(path).read_text(encoding="utf-8")
    specs = rules_io.import_rules(text, fmt)
    with make_session_factory(engine)() as s:
        added, skipped = rules_io.import_upsert(s, specs)
        typer.echo(f"added={added} skipped={skipped}")


@db_app.command("upgrade")
def db_upgrade(revision: str = typer.Argument("head")) -> None:
    """运行 Alembic 迁移至目标 revision（默认 head）。"""
    from pixall.storage.engine import build_engine, current_revision, upgrade_db

    cfg = load_config()
    engine = build_engine(cfg)
    upgrade_db(engine, revision)
    typer.echo(f"OK revision={current_revision(engine)}")


@db_app.command("current")
def db_current() -> None:
    """查看当前数据库 Alembic revision。"""
    from pixall.storage.engine import build_engine, current_revision

    cfg = load_config()
    engine = build_engine(cfg)
    typer.echo(str(current_revision(engine) or "(uninitialized)"))


@app.command()
def openapi(
    output: str | None = typer.Option(None, "--output", "-o", help="导出文件路径（默认输出到 stdout）"),
) -> None:
    """零凭据导出当前 FastAPI OpenAPI schema JSON（供客户端契约生成）。"""
    import json as _json
    from pathlib import Path

    from pixall.server.app import build_openapi_schema

    cfg = load_config()
    text = _json.dumps(build_openapi_schema(cfg), ensure_ascii=False, indent=2) + "\n"
    if output:
        dest = Path(output)
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(dest.suffix + ".tmp")
        tmp.write_text(text, encoding="utf-8", newline="\n")
        tmp.replace(dest)
        typer.echo(f"OK openapi={dest}")
    else:
        typer.echo(text, nl=False)


@app.command()
def serve(host: str | None = typer.Option(None), port: int | None = typer.Option(None)) -> None:
    """HTTP+WS 服务（FR-C3）。"""
    import uvicorn

    from pixall.server.app import create_app

    cfg = load_config()
    if host:
        cfg["server"]["host"] = host
    if port:
        cfg["server"]["port"] = port
    application = create_app(cfg)
    uvicorn.run(application, host=cfg["server"]["host"], port=cfg["server"]["port"])


@app.command()
def status() -> None:
    """引擎状态摘要：任务/账号/规则计数。"""
    from sqlalchemy import func, select

    from pixall.storage.engine import build_engine, init_db, make_session_factory
    from pixall.storage.orm import Account, Job, Rule

    cfg = load_config()
    engine = build_engine(cfg)
    init_db(engine)
    with make_session_factory(engine)() as s:
        typer.echo(f"accounts: {s.execute(select(func.count(Account.id))).scalar()}")
        typer.echo(f"jobs:     {s.execute(select(func.count(Job.id))).scalar()}")
        typer.echo(f"rules:    {s.execute(select(func.count(Rule.id))).scalar()}")


if __name__ == "__main__":
    app()
