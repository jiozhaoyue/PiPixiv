package com.mrl.pixiv.setting.engine

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Add
import androidx.compose.material.icons.rounded.ArrowDropDown
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material3.Button
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.mrl.pixiv.common.data.engine.EngineJobOut
import com.mrl.pixiv.common.util.RStrings
import com.mrl.pixiv.strings.engine_create_job
import com.mrl.pixiv.strings.engine_job_action_cancel
import com.mrl.pixiv.strings.engine_job_action_pardon
import com.mrl.pixiv.strings.engine_job_action_pause
import com.mrl.pixiv.strings.engine_job_action_resume
import com.mrl.pixiv.strings.engine_job_action_retry
import com.mrl.pixiv.strings.engine_job_param_hint_artist
import com.mrl.pixiv.strings.engine_job_param_hint_manual_ids
import com.mrl.pixiv.strings.engine_job_param_hint_ranking
import com.mrl.pixiv.strings.engine_job_param_hint_related
import com.mrl.pixiv.strings.engine_job_param_hint_tag
import com.mrl.pixiv.strings.engine_job_param_label
import com.mrl.pixiv.strings.engine_job_source_label
import com.mrl.pixiv.strings.engine_jobs_empty
import com.mrl.pixiv.strings.engine_jobs_section
import com.mrl.pixiv.strings.engine_refresh
import com.mrl.pixiv.strings.engine_reservoir_only
import com.mrl.pixiv.strings.engine_source_bookmarks
import com.mrl.pixiv.strings.engine_source_follows
import com.mrl.pixiv.strings.engine_source_manual_ids
import com.mrl.pixiv.strings.engine_source_ranking
import com.mrl.pixiv.strings.engine_source_related
import com.mrl.pixiv.strings.engine_source_related_bfs
import com.mrl.pixiv.strings.engine_source_related_dfs
import com.mrl.pixiv.strings.engine_source_specific_artist
import com.mrl.pixiv.strings.engine_source_tag_search
import com.mrl.pixiv.strings.engine_source_tag_time_slice
import org.jetbrains.compose.resources.stringResource

/** 抓取任务新建与队列控制区块。 */
@Composable
internal fun EngineJobsSection(
    uiState: EngineCockpitUiState,
    onCreateJob: (EngineJobSourceType, String, Boolean) -> Unit,
    onPauseJob: (String) -> Unit,
    onResumeJob: (String) -> Unit,
    onCancelJob: (String) -> Unit,
    onRetryJob: (String) -> Unit,
    onPardonJob: (String) -> Unit,
    onRefresh: () -> Unit,
    modifier: Modifier = Modifier,
) {
    var selectedSourceName by rememberSaveable { mutableStateOf(EngineJobSourceType.SPECIFIC_ARTIST.name) }
    val selectedSource = remember(selectedSourceName) {
        EngineJobSourceType.entries.firstOrNull { it.name == selectedSourceName }
            ?: EngineJobSourceType.SPECIFIC_ARTIST
    }
    var paramText by rememberSaveable { mutableStateOf("") }
    var reservoirOnly by rememberSaveable { mutableStateOf(false) }
    var sourceMenuExpanded by remember { mutableStateOf(false) }

    Column(
        modifier = modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        ElevatedCard(modifier = Modifier.fillMaxWidth()) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Box {
                    OutlinedButton(onClick = { sourceMenuExpanded = true }) {
                        Text(
                            text = "${stringResource(RStrings.engine_job_source_label)}: ${sourceLabel(selectedSource)}",
                        )
                        Icon(imageVector = Icons.Rounded.ArrowDropDown, contentDescription = null)
                    }
                    DropdownMenu(
                        expanded = sourceMenuExpanded,
                        onDismissRequest = { sourceMenuExpanded = false },
                    ) {
                        EngineJobSourceType.entries.forEach { source ->
                            DropdownMenuItem(
                                text = { Text(sourceLabel(source)) },
                                onClick = {
                                    selectedSourceName = source.name
                                    sourceMenuExpanded = false
                                },
                            )
                        }
                    }
                }
                if (selectedSource.requiresParam) {
                    OutlinedTextField(
                        value = paramText,
                        onValueChange = { paramText = it },
                        modifier = Modifier.fillMaxWidth(),
                        label = { Text(stringResource(RStrings.engine_job_param_label)) },
                        placeholder = { Text(sourceParamHint(selectedSource)) },
                        singleLine = true,
                    )
                }
                if (uiState.lastLiveEvent != null) {
                    Text(
                        text = "WS: ${uiState.lastLiveEvent}",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.primary,
                    )
                }
                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    androidx.compose.material3.FilterChip(
                        selected = reservoirOnly,
                        onClick = { reservoirOnly = !reservoirOnly },
                        label = { Text(stringResource(RStrings.engine_reservoir_only)) },
                    )
                }
                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Button(
                        onClick = { onCreateJob(selectedSource, paramText, reservoirOnly) },
                        enabled = !uiState.busy,
                    ) {
                        Icon(
                            imageVector = Icons.Rounded.Add,
                            contentDescription = null,
                            modifier = Modifier.padding(end = 4.dp),
                        )
                        Text(stringResource(RStrings.engine_create_job))
                    }
                    OutlinedButton(
                        onClick = onRefresh,
                        enabled = !uiState.loading,
                    ) {
                        Icon(
                            imageVector = Icons.Rounded.Refresh,
                            contentDescription = null,
                            modifier = Modifier.padding(end = 4.dp),
                        )
                        Text(stringResource(RStrings.engine_refresh))
                    }
                }
            }
        }

        Text(
            text = stringResource(RStrings.engine_jobs_section),
            style = MaterialTheme.typography.titleSmall,
            color = MaterialTheme.colorScheme.primary,
            modifier = Modifier.padding(top = 4.dp, start = 4.dp),
        )
        if (uiState.jobs.isEmpty()) {
            ElevatedCard(modifier = Modifier.fillMaxWidth()) {
                Text(
                    text = stringResource(RStrings.engine_jobs_empty),
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(16.dp),
                )
            }
        } else {
            uiState.jobs.forEach { job ->
                EngineJobCard(
                    job = job,
                    busy = uiState.busy,
                    onPause = { onPauseJob(job.id) },
                    onResume = { onResumeJob(job.id) },
                    onCancel = { onCancelJob(job.id) },
                    onRetry = { onRetryJob(job.id) },
                    onPardon = { onPardonJob(job.id) },
                )
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun EngineJobCard(
    job: EngineJobOut,
    busy: Boolean,
    onPause: () -> Unit,
    onResume: () -> Unit,
    onCancel: () -> Unit,
    onRetry: () -> Unit,
    onPardon: () -> Unit,
    modifier: Modifier = Modifier,
) {
    ElevatedCard(modifier = modifier.fillMaxWidth()) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text(
                text = "${job.sourceType} · ${job.status}",
                style = MaterialTheme.typography.titleSmall,
            )
            Text(
                text = "${job.sourcePlatform} / ${job.type} · #${job.id.take(8)}",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            if (job.error.isNotBlank()) {
                Text(
                    text = job.error,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.error,
                )
            }
            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                FilledTonalButton(onClick = onPause, enabled = !busy) {
                    Text(stringResource(RStrings.engine_job_action_pause))
                }
                FilledTonalButton(onClick = onResume, enabled = !busy) {
                    Text(stringResource(RStrings.engine_job_action_resume))
                }
                OutlinedButton(onClick = onRetry, enabled = !busy) {
                    Text(stringResource(RStrings.engine_job_action_retry))
                }
                OutlinedButton(onClick = onPardon, enabled = !busy) {
                    Text(stringResource(RStrings.engine_job_action_pardon))
                }
                OutlinedButton(onClick = onCancel, enabled = !busy) {
                    Text(stringResource(RStrings.engine_job_action_cancel))
                }
            }
        }
    }
}

@Composable
private fun sourceLabel(source: EngineJobSourceType): String = when (source) {
    EngineJobSourceType.SPECIFIC_ARTIST -> stringResource(RStrings.engine_source_specific_artist)
    EngineJobSourceType.TAG_SEARCH -> stringResource(RStrings.engine_source_tag_search)
    EngineJobSourceType.TAG_TIME_SLICE -> stringResource(RStrings.engine_source_tag_time_slice)
    EngineJobSourceType.RANKING -> stringResource(RStrings.engine_source_ranking)
    EngineJobSourceType.ACCOUNT_FOLLOWS -> stringResource(RStrings.engine_source_follows)
    EngineJobSourceType.ACCOUNT_BOOKMARKS -> stringResource(RStrings.engine_source_bookmarks)
    EngineJobSourceType.RELATED -> stringResource(RStrings.engine_source_related)
    EngineJobSourceType.RELATED_BFS -> stringResource(RStrings.engine_source_related_bfs)
    EngineJobSourceType.RELATED_DFS -> stringResource(RStrings.engine_source_related_dfs)
    EngineJobSourceType.MANUAL_IDS -> stringResource(RStrings.engine_source_manual_ids)
}

@Composable
private fun sourceParamHint(source: EngineJobSourceType): String = when (source) {
    EngineJobSourceType.SPECIFIC_ARTIST -> stringResource(RStrings.engine_job_param_hint_artist)
    EngineJobSourceType.TAG_SEARCH,
    EngineJobSourceType.TAG_TIME_SLICE -> stringResource(RStrings.engine_job_param_hint_tag)
    EngineJobSourceType.RANKING -> stringResource(RStrings.engine_job_param_hint_ranking)
    EngineJobSourceType.RELATED,
    EngineJobSourceType.RELATED_BFS,
    EngineJobSourceType.RELATED_DFS -> stringResource(RStrings.engine_job_param_hint_related)
    EngineJobSourceType.MANUAL_IDS -> stringResource(RStrings.engine_job_param_hint_manual_ids)
    EngineJobSourceType.ACCOUNT_FOLLOWS,
    EngineJobSourceType.ACCOUNT_BOOKMARKS -> ""
}
