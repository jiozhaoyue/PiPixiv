package com.mrl.pixiv.setting.engine

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Clear
import androidx.compose.material.icons.rounded.Delete
import androidx.compose.material.icons.rounded.Dns
import androidx.compose.material.icons.rounded.Download
import androidx.compose.material.icons.rounded.FilterAlt
import androidx.compose.material.icons.rounded.NetworkCheck
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Visibility
import androidx.compose.material.icons.rounded.VisibilityOff
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import com.mrl.pixiv.common.data.engine.EngineAccountOut
import com.mrl.pixiv.common.data.engine.EngineStatusResp
import com.mrl.pixiv.common.util.RStrings
import com.mrl.pixiv.setting.components.SettingGroup
import com.mrl.pixiv.setting.components.SettingSwitchRow
import com.mrl.pixiv.strings.curated_title
import com.mrl.pixiv.strings.engine_accounts_empty
import com.mrl.pixiv.strings.engine_accounts_section
import com.mrl.pixiv.strings.engine_base_url_label
import com.mrl.pixiv.strings.engine_bearer_token_label
import com.mrl.pixiv.strings.engine_clear
import com.mrl.pixiv.strings.engine_connection_section
import com.mrl.pixiv.strings.engine_delegate_downloads
import com.mrl.pixiv.strings.engine_delegate_downloads_desc
import com.mrl.pixiv.strings.engine_delete
import com.mrl.pixiv.strings.engine_enable
import com.mrl.pixiv.strings.engine_enable_desc
import com.mrl.pixiv.strings.engine_reset_default_url
import com.mrl.pixiv.strings.engine_save_and_test
import com.mrl.pixiv.strings.engine_status_error_prefix
import com.mrl.pixiv.strings.engine_status_files
import com.mrl.pixiv.strings.engine_status_summary
import com.mrl.pixiv.strings.engine_status_title
import com.mrl.pixiv.strings.engine_sync_mute_rules
import com.mrl.pixiv.strings.engine_sync_mute_rules_desc
import org.jetbrains.compose.resources.stringResource

/** 引擎连接配置、状态探测结果与账号池区块。 */
@Composable
internal fun EngineConnectionSection(
    uiState: EngineCockpitUiState,
    onEnabledChange: (Boolean) -> Unit,
    onDelegateDownloadsChange: (Boolean) -> Unit,
    onSyncMuteRulesChange: (Boolean) -> Unit,
    onBaseUrlChange: (String) -> Unit,
    onBearerTokenChange: (String) -> Unit,
    onResetDefaultUrl: () -> Unit,
    onSaveAndTest: () -> Unit,
    onDeleteAccount: (String) -> Unit,
    onOpenAiCuratedFeed: () -> Unit,
    modifier: Modifier = Modifier,
) {
    var tokenVisible by remember { mutableStateOf(false) }

    Column(
        modifier = modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        SettingGroup(title = stringResource(RStrings.engine_connection_section)) {
            item {
                SettingSwitchRow(
                    title = stringResource(RStrings.engine_enable),
                    icon = Icons.Rounded.Dns,
                    checked = uiState.enabled,
                    onCheckedChange = onEnabledChange,
                    supportingText = stringResource(RStrings.engine_enable_desc),
                )
            }
            item {
                SettingSwitchRow(
                    title = stringResource(RStrings.engine_delegate_downloads),
                    icon = Icons.Rounded.Download,
                    checked = uiState.delegateDownloads,
                    onCheckedChange = onDelegateDownloadsChange,
                    supportingText = stringResource(RStrings.engine_delegate_downloads_desc),
                    enabled = uiState.enabled,
                )
            }
            item {
                SettingSwitchRow(
                    title = stringResource(RStrings.engine_sync_mute_rules),
                    icon = Icons.Rounded.FilterAlt,
                    checked = uiState.syncMuteRules,
                    onCheckedChange = onSyncMuteRulesChange,
                    supportingText = stringResource(RStrings.engine_sync_mute_rules_desc),
                    enabled = uiState.enabled,
                )
            }
        }

        ElevatedCard(modifier = Modifier.fillMaxWidth()) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                OutlinedTextField(
                    value = uiState.baseUrl,
                    onValueChange = onBaseUrlChange,
                    modifier = Modifier.fillMaxWidth(),
                    label = { Text(stringResource(RStrings.engine_base_url_label)) },
                    singleLine = true,
                    trailingIcon = {
                        if (uiState.baseUrl.isNotEmpty()) {
                            IconButton(onClick = { onBaseUrlChange("") }) {
                                Icon(
                                    imageVector = Icons.Rounded.Clear,
                                    contentDescription = stringResource(RStrings.engine_clear),
                                )
                            }
                        }
                    },
                )
                OutlinedTextField(
                    value = uiState.bearerToken,
                    onValueChange = onBearerTokenChange,
                    modifier = Modifier.fillMaxWidth(),
                    label = { Text(stringResource(RStrings.engine_bearer_token_label)) },
                    singleLine = true,
                    visualTransformation = if (tokenVisible) {
                        VisualTransformation.None
                    } else {
                        PasswordVisualTransformation()
                    },
                    trailingIcon = {
                        Row {
                            IconButton(onClick = { tokenVisible = !tokenVisible }) {
                                Icon(
                                    imageVector = if (tokenVisible) {
                                        Icons.Rounded.VisibilityOff
                                    } else {
                                        Icons.Rounded.Visibility
                                    },
                                    contentDescription = null,
                                )
                            }
                            if (uiState.bearerToken.isNotEmpty()) {
                                IconButton(onClick = { onBearerTokenChange("") }) {
                                    Icon(
                                        imageVector = Icons.Rounded.Clear,
                                        contentDescription = stringResource(RStrings.engine_clear),
                                    )
                                }
                            }
                        }
                    },
                )
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Button(
                        onClick = onSaveAndTest,
                        enabled = !uiState.loading,
                    ) {
                        if (uiState.loading) {
                            CircularProgressIndicator(
                                modifier = Modifier
                                    .padding(end = 8.dp)
                                    .size(16.dp),
                                strokeWidth = 2.dp,
                            )
                        } else {
                            Icon(
                                imageVector = Icons.Rounded.NetworkCheck,
                                contentDescription = null,
                                modifier = Modifier
                                    .padding(end = 6.dp)
                                    .size(18.dp),
                            )
                        }
                        Text(stringResource(RStrings.engine_save_and_test))
                    }
                    OutlinedButton(onClick = onResetDefaultUrl) {
                        Icon(
                            imageVector = Icons.Rounded.Refresh,
                            contentDescription = null,
                            modifier = Modifier
                                .padding(end = 4.dp)
                                .size(18.dp),
                        )
                        Text(stringResource(RStrings.engine_reset_default_url))
                    }
                }
                Text(
                    text = "Swagger UI (LAN): ${uiState.swaggerDocsUrl}",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                OutlinedButton(onClick = onOpenAiCuratedFeed) {
                    Text(stringResource(RStrings.curated_title))
                }
            }
        }

        EngineStatusCard(
            status = uiState.status,
            error = uiState.statusError,
        )

        Text(
            text = stringResource(RStrings.engine_accounts_section),
            style = MaterialTheme.typography.titleSmall,
            color = MaterialTheme.colorScheme.primary,
            modifier = Modifier.padding(top = 4.dp, start = 4.dp),
        )
        if (uiState.accounts.isEmpty()) {
            ElevatedCard(modifier = Modifier.fillMaxWidth()) {
                Text(
                    text = stringResource(RStrings.engine_accounts_empty),
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(16.dp),
                )
            }
        } else {
            uiState.accounts.forEach { account ->
                EngineAccountCard(
                    account = account,
                    busy = uiState.busy,
                    onDelete = { onDeleteAccount(account.id) },
                )
            }
        }
    }
}

@Composable
private fun EngineStatusCard(
    status: EngineStatusResp?,
    error: String?,
    modifier: Modifier = Modifier,
) {
    if (status == null && error == null) return
    ElevatedCard(modifier = modifier.fillMaxWidth()) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            Text(
                text = stringResource(RStrings.engine_status_title),
                style = MaterialTheme.typography.titleSmall,
            )
            if (error != null) {
                Text(
                    text = stringResource(RStrings.engine_status_error_prefix, error),
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.error,
                )
            } else if (status != null) {
                Text(
                    text = stringResource(
                        RStrings.engine_status_summary,
                        status.version,
                        status.accountsTotal,
                        status.jobsTotal,
                        status.eventsRecent,
                    ),
                    style = MaterialTheme.typography.bodyMedium,
                )
                val filesText = status.files.entries.joinToString(" · ") { "${it.key}=${it.value}" }
                if (filesText.isNotEmpty()) {
                    Text(
                        text = stringResource(RStrings.engine_status_files, filesText),
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
    }
}

@Composable
private fun EngineAccountCard(
    account: EngineAccountOut,
    busy: Boolean,
    onDelete: () -> Unit,
    modifier: Modifier = Modifier,
) {
    ElevatedCard(modifier = modifier.fillMaxWidth()) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 12.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Column(
                modifier = Modifier.weight(1f),
                verticalArrangement = Arrangement.spacedBy(2.dp),
            ) {
                Text(
                    text = "${account.alias} (${account.platform})",
                    style = MaterialTheme.typography.titleSmall,
                )
                Text(
                    text = "${account.status} · ${account.healthScore} · ${account.tokenMasked}",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            IconButton(
                onClick = onDelete,
                enabled = !busy,
            ) {
                Icon(
                    imageVector = Icons.Rounded.Delete,
                    contentDescription = stringResource(RStrings.engine_delete),
                    tint = MaterialTheme.colorScheme.error,
                )
            }
        }
    }
}
