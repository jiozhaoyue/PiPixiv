package com.mrl.pixiv.setting.curated

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material.icons.automirrored.rounded.ArrowForward
import androidx.compose.material.icons.rounded.AutoAwesome
import androidx.compose.material.icons.rounded.AutoDelete
import androidx.compose.material.icons.rounded.Cloud
import androidx.compose.material.icons.rounded.Download
import androidx.compose.material.icons.rounded.Favorite
import androidx.compose.material.icons.rounded.HideImage
import androidx.compose.material.icons.rounded.History
import androidx.compose.material.icons.rounded.ImportExport
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Style
import androidx.compose.material.icons.rounded.Tune
import androidx.compose.material.icons.rounded.Upload
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.mrl.pixiv.common.data.preference.ScoredFeedItem
import com.mrl.pixiv.common.data.preference.SessionExploreMode
import com.mrl.pixiv.common.router.NavigationManager
import com.mrl.pixiv.common.router.currentNavigationManager
import com.mrl.pixiv.common.util.RStrings
import com.mrl.pixiv.setting.components.SettingGroup
import com.mrl.pixiv.setting.components.SettingPageColumn
import com.mrl.pixiv.setting.components.SettingSwitchRow
import com.mrl.pixiv.strings.back
import com.mrl.pixiv.strings.curated_action_dislike
import com.mrl.pixiv.strings.curated_action_like
import com.mrl.pixiv.strings.curated_action_push_dl
import com.mrl.pixiv.strings.curated_action_skip
import com.mrl.pixiv.strings.curated_action_tombstone
import com.mrl.pixiv.strings.curated_empty
import com.mrl.pixiv.strings.curated_fetch_ranking
import com.mrl.pixiv.strings.curated_focus_mode
import com.mrl.pixiv.strings.curated_focus_mode_desc
import com.mrl.pixiv.strings.curated_implicit_signals
import com.mrl.pixiv.strings.curated_implicit_signals_desc
import com.mrl.pixiv.strings.curated_mode_balanced
import com.mrl.pixiv.strings.curated_mode_explore
import com.mrl.pixiv.strings.curated_mode_pure
import com.mrl.pixiv.strings.curated_show_controls
import com.mrl.pixiv.strings.curated_show_controls_desc
import com.mrl.pixiv.strings.curated_snackbar_crawled
import com.mrl.pixiv.strings.curated_snackbar_exported
import com.mrl.pixiv.strings.curated_snackbar_imported
import com.mrl.pixiv.strings.curated_snackbar_outbox_synced
import com.mrl.pixiv.strings.curated_snackbar_pushed
import com.mrl.pixiv.strings.curated_snackbar_trained
import com.mrl.pixiv.strings.curated_snackbar_undone
import com.mrl.pixiv.strings.curated_stats_summary
import com.mrl.pixiv.strings.curated_sync_outbox
import com.mrl.pixiv.strings.curated_title
import com.mrl.pixiv.strings.curated_train_now
import com.mrl.pixiv.strings.curated_undo
import com.mrl.pixiv.strings.curated_use_remote
import com.mrl.pixiv.strings.curated_use_remote_desc
import com.mrl.pixiv.strings.export_data
import com.mrl.pixiv.strings.import_data
import io.github.vinceglb.filekit.dialogs.FileKitDialogSettings
import io.github.vinceglb.filekit.dialogs.FileKitType
import io.github.vinceglb.filekit.dialogs.compose.rememberFilePickerLauncher
import io.github.vinceglb.filekit.dialogs.compose.rememberFileSaverLauncher
import org.jetbrains.compose.resources.getString
import org.jetbrains.compose.resources.stringResource
import org.koin.compose.viewmodel.koinViewModel
import kotlin.time.Clock
import kotlin.time.ExperimentalTime

/** AI 精选流与专注滑卡页面（支持本地离线训练/爬虫、口味包导入导出及局域网引擎协同）。 */
@OptIn(ExperimentalLayoutApi::class, ExperimentalTime::class)
@Composable
fun AiCuratedFeedScreen(
    modifier: Modifier = Modifier,
    navigationManager: NavigationManager = currentNavigationManager(),
    viewModel: AiCuratedFeedViewModel = koinViewModel(),
) {
    val uiState by viewModel.state.collectAsStateWithLifecycle()
    val snackbarHostState = remember { SnackbarHostState() }

    val exportPackLauncher = rememberFileSaverLauncher(
        dialogSettings = FileKitDialogSettings.createDefault(),
    ) { file ->
        file?.let { viewModel.exportTastePack(it) }
    }

    val importPackLauncher = rememberFilePickerLauncher(
        type = FileKitType.File(extensions = listOf("zip")),
    ) { file ->
        file?.let { viewModel.importTastePack(it) }
    }

    LaunchedEffect(viewModel) {
        viewModel.events.collect { event ->
            val msg = when (event) {
                is CuratedFeedEvent.Trained -> getString(
                    RStrings.curated_snackbar_trained,
                    event.backend,
                    event.samples,
                )
                is CuratedFeedEvent.OutboxSynced -> getString(
                    RStrings.curated_snackbar_outbox_synced,
                    event.accepted,
                    event.duplicates,
                )
                is CuratedFeedEvent.Crawled -> getString(
                    RStrings.curated_snackbar_crawled,
                    event.count,
                )
                is CuratedFeedEvent.PushedToEngine -> getString(
                    RStrings.curated_snackbar_pushed,
                    event.postId,
                )
                CuratedFeedEvent.Undone -> getString(RStrings.curated_snackbar_undone)
                CuratedFeedEvent.Exported -> getString(RStrings.curated_snackbar_exported)
                is CuratedFeedEvent.Imported -> getString(
                    RStrings.curated_snackbar_imported,
                    event.channels,
                    event.events,
                )
                is CuratedFeedEvent.ErrorMessage -> event.message
            }
            snackbarHostState.showSnackbar(msg)
        }
    }

    Scaffold(
        modifier = modifier,
        snackbarHost = { SnackbarHost(hostState = snackbarHostState) },
        topBar = {
            TopAppBar(
                title = { Text(stringResource(RStrings.curated_title)) },
                navigationIcon = {
                    IconButton(onClick = navigationManager::popBackStack) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Rounded.ArrowBack,
                            contentDescription = stringResource(RStrings.back),
                        )
                    }
                },
                actions = {
                    if (uiState.lastUndoEventId != null) {
                        IconButton(onClick = viewModel::undoLast) {
                            Icon(
                                imageVector = Icons.Rounded.History,
                                contentDescription = stringResource(RStrings.curated_undo),
                            )
                        }
                    }
                    IconButton(onClick = viewModel::refreshFeed, enabled = !uiState.busy) {
                        Icon(
                            imageVector = Icons.Rounded.Refresh,
                            contentDescription = null,
                        )
                    }
                },
            )
        },
    ) { innerPadding ->
        SettingPageColumn(
            innerPadding = PaddingValues(
                top = innerPadding.calculateTopPadding(),
                bottom = innerPadding.calculateBottomPadding() + 16.dp,
            ),
        ) {
            CuratedControlsPanel(
                uiState = uiState,
                onSelectMode = viewModel::selectExploreMode,
                onToggleRemote = viewModel::setUseRemoteEngine,
                onToggleFocus = viewModel::setFocusSwipeMode,
                onToggleControls = viewModel::setShowFeedbackControls,
                onToggleImplicit = viewModel::setCollectImplicitSignals,
                onFetchRanking = viewModel::fetchLocalRankingSeed,
                onTrain = viewModel::trainNow,
                onSyncOutbox = viewModel::syncOutboxToEngine,
                onExportPack = {
                    val suggested = "pixall_taste_pack_${Clock.System.now().toEpochMilliseconds()}"
                    exportPackLauncher.launch(suggestedName = suggested, defaultExtension = "zip")
                },
                onImportPack = { importPackLauncher.launch() },
            )

            if (uiState.items.isEmpty()) {
                ElevatedCard(modifier = Modifier.fillMaxWidth()) {
                    Text(
                        text = stringResource(RStrings.curated_empty),
                        style = MaterialTheme.typography.bodyMedium,
                        modifier = Modifier.padding(16.dp),
                    )
                }
            } else if (uiState.focusSwipeMode) {
                val active = uiState.items[uiState.activeIndex.coerceIn(0, uiState.items.lastIndex)]
                CuratedItemCard(
                    item = active,
                    showFeedbackControls = uiState.showFeedbackControls,
                    onAction = { action -> viewModel.recordAction(active, action) },
                    onCorrectTag = { tag, positive -> viewModel.correctTag(tag, positive) },
                    onPushEngine = { viewModel.pushToEngineDownload(active.postId) },
                )
            } else {
                uiState.items.forEach { item ->
                    CuratedItemCard(
                        item = item,
                        showFeedbackControls = uiState.showFeedbackControls,
                        onAction = { action -> viewModel.recordAction(item, action) },
                        onCorrectTag = { tag, positive -> viewModel.correctTag(tag, positive) },
                        onPushEngine = { viewModel.pushToEngineDownload(item.postId) },
                    )
                }
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun CuratedControlsPanel(
    uiState: CuratedFeedUiState,
    onSelectMode: (SessionExploreMode) -> Unit,
    onToggleRemote: (Boolean) -> Unit,
    onToggleFocus: (Boolean) -> Unit,
    onToggleControls: (Boolean) -> Unit,
    onToggleImplicit: (Boolean) -> Unit,
    onFetchRanking: () -> Unit,
    onTrain: () -> Unit,
    onSyncOutbox: () -> Unit,
    onExportPack: () -> Unit,
    onImportPack: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        ElevatedCard(modifier = Modifier.fillMaxWidth()) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                Text(
                    text = stringResource(
                        RStrings.curated_stats_summary,
                        uiState.reservoirCount,
                        uiState.trainedSamples,
                        uiState.outboxCount,
                    ),
                    style = MaterialTheme.typography.bodyMedium,
                )
                FlowRow(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    FilterChip(
                        selected = uiState.exploreMode == SessionExploreMode.PURE,
                        onClick = { onSelectMode(SessionExploreMode.PURE) },
                        label = { Text(stringResource(RStrings.curated_mode_pure)) },
                    )
                    FilterChip(
                        selected = uiState.exploreMode == SessionExploreMode.BALANCED,
                        onClick = { onSelectMode(SessionExploreMode.BALANCED) },
                        label = { Text(stringResource(RStrings.curated_mode_balanced)) },
                    )
                    FilterChip(
                        selected = uiState.exploreMode == SessionExploreMode.EXPLORE,
                        onClick = { onSelectMode(SessionExploreMode.EXPLORE) },
                        label = { Text(stringResource(RStrings.curated_mode_explore)) },
                    )
                }
                FlowRow(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    Button(onClick = onTrain, enabled = !uiState.busy) {
                        Icon(
                            imageVector = Icons.Rounded.Tune,
                            contentDescription = null,
                            modifier = Modifier.padding(end = 4.dp),
                        )
                        Text(stringResource(RStrings.curated_train_now))
                    }
                    FilledTonalButton(onClick = onFetchRanking, enabled = !uiState.busy) {
                        Icon(
                            imageVector = Icons.Rounded.AutoAwesome,
                            contentDescription = null,
                            modifier = Modifier.padding(end = 4.dp),
                        )
                        Text(stringResource(RStrings.curated_fetch_ranking))
                    }
                    OutlinedButton(onClick = onSyncOutbox, enabled = !uiState.busy && uiState.outboxCount > 0) {
                        Icon(
                            imageVector = Icons.Rounded.ImportExport,
                            contentDescription = null,
                            modifier = Modifier.padding(end = 4.dp),
                        )
                        Text(stringResource(RStrings.curated_sync_outbox))
                    }
                    OutlinedButton(onClick = onExportPack, enabled = !uiState.busy) {
                        Icon(
                            imageVector = Icons.Rounded.Upload,
                            contentDescription = null,
                            modifier = Modifier.padding(end = 4.dp),
                        )
                        Text(stringResource(RStrings.export_data))
                    }
                    OutlinedButton(onClick = onImportPack, enabled = !uiState.busy) {
                        Icon(
                            imageVector = Icons.Rounded.Download,
                            contentDescription = null,
                            modifier = Modifier.padding(end = 4.dp),
                        )
                        Text(stringResource(RStrings.import_data))
                    }
                }
            }
        }

        SettingGroup(title = stringResource(RStrings.curated_title)) {
            item {
                SettingSwitchRow(
                    title = stringResource(RStrings.curated_use_remote),
                    icon = Icons.Rounded.Cloud,
                    checked = uiState.useRemoteEngine,
                    onCheckedChange = onToggleRemote,
                    supportingText = stringResource(RStrings.curated_use_remote_desc),
                )
            }
            item {
                SettingSwitchRow(
                    title = stringResource(RStrings.curated_focus_mode),
                    icon = Icons.Rounded.Style,
                    checked = uiState.focusSwipeMode,
                    onCheckedChange = onToggleFocus,
                    supportingText = stringResource(RStrings.curated_focus_mode_desc),
                )
            }
            item {
                SettingSwitchRow(
                    title = stringResource(RStrings.curated_show_controls),
                    icon = Icons.Rounded.Favorite,
                    checked = uiState.showFeedbackControls,
                    onCheckedChange = onToggleControls,
                    supportingText = stringResource(RStrings.curated_show_controls_desc),
                )
            }
            item {
                SettingSwitchRow(
                    title = stringResource(RStrings.curated_implicit_signals),
                    icon = Icons.Rounded.AutoAwesome,
                    checked = uiState.collectImplicitSignals,
                    onCheckedChange = onToggleImplicit,
                    supportingText = stringResource(RStrings.curated_implicit_signals_desc),
                )
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun CuratedItemCard(
    item: ScoredFeedItem,
    showFeedbackControls: Boolean,
    onAction: (String) -> Unit,
    onCorrectTag: (String, Boolean) -> Unit,
    onPushEngine: () -> Unit,
    modifier: Modifier = Modifier,
) {
    ElevatedCard(modifier = modifier.fillMaxWidth()) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = item.title.ifEmpty { "#${item.postId}" },
                    style = MaterialTheme.typography.titleSmall,
                    modifier = Modifier.weight(1f),
                )
                Text(
                    text = "${item.score} · ${item.bucket}",
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.primary,
                )
            }
            Text(
                text = "${item.creatorName.ifEmpty { item.creatorId }} · #${item.postId}",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            if (item.reasons.isNotEmpty()) {
                FlowRow(
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    verticalArrangement = Arrangement.spacedBy(4.dp),
                ) {
                    item.reasons.forEach { reason ->
                        val sign = if (reason.delta >= 0) "+" else ""
                        AssistChip(
                            onClick = { onCorrectTag(reason.key, reason.delta < 0) },
                            label = { Text("${reason.key} $sign${reason.delta}") },
                        )
                    }
                }
            }
            if (showFeedbackControls) {
                FlowRow(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    FilledTonalButton(onClick = { onAction("like") }) {
                        Icon(Icons.Rounded.Favorite, contentDescription = null, modifier = Modifier.padding(end = 4.dp))
                        Text(stringResource(RStrings.curated_action_like))
                    }
                    OutlinedButton(onClick = { onAction("skip") }) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Rounded.ArrowForward,
                            contentDescription = null,
                            modifier = Modifier.padding(end = 4.dp),
                        )
                        Text(stringResource(RStrings.curated_action_skip))
                    }
                    OutlinedButton(onClick = { onAction("dislike") }) {
                        Icon(
                            imageVector = Icons.Rounded.HideImage,
                            contentDescription = null,
                            modifier = Modifier.padding(end = 4.dp),
                        )
                        Text(stringResource(RStrings.curated_action_dislike))
                    }
                    OutlinedButton(onClick = { onAction("tombstone") }) {
                        Icon(
                            imageVector = Icons.Rounded.AutoDelete,
                            contentDescription = null,
                            modifier = Modifier.padding(end = 4.dp),
                        )
                        Text(stringResource(RStrings.curated_action_tombstone))
                    }
                    OutlinedButton(onClick = onPushEngine) {
                        Icon(
                            imageVector = Icons.Rounded.Download,
                            contentDescription = null,
                            modifier = Modifier.padding(end = 4.dp),
                        )
                        Text(stringResource(RStrings.curated_action_push_dl))
                    }
                }
            }
        }
    }
}
