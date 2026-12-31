package com.mrl.pixiv.setting.engine

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.IconButtonDefaults
import androidx.compose.material3.PrimaryTabRow
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Tab
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.mrl.pixiv.common.router.NavigationManager
import com.mrl.pixiv.common.router.currentNavigationManager
import com.mrl.pixiv.common.util.RStrings
import com.mrl.pixiv.setting.components.SettingPageColumn
import com.mrl.pixiv.strings.back
import com.mrl.pixiv.strings.engine_account_deleted
import com.mrl.pixiv.strings.engine_cockpit_title
import com.mrl.pixiv.strings.engine_connected_msg
import com.mrl.pixiv.strings.engine_invalid_job_param
import com.mrl.pixiv.strings.engine_invalid_rule_value
import com.mrl.pixiv.strings.engine_job_created
import com.mrl.pixiv.strings.engine_job_pardoned
import com.mrl.pixiv.strings.engine_job_retried
import com.mrl.pixiv.strings.engine_job_updated
import com.mrl.pixiv.strings.engine_refresh
import com.mrl.pixiv.strings.engine_rule_created
import com.mrl.pixiv.strings.engine_rule_deleted
import com.mrl.pixiv.strings.engine_rules_reevaluated
import com.mrl.pixiv.strings.engine_tab_connection
import com.mrl.pixiv.strings.engine_tab_jobs
import com.mrl.pixiv.strings.engine_tab_rules
import org.jetbrains.compose.resources.getString
import org.jetbrains.compose.resources.stringResource
import org.koin.compose.viewmodel.koinViewModel

/** PixAll 引擎设置与驾驶舱主页面。 */
@Composable
fun EngineSettingScreen(
    modifier: Modifier = Modifier,
    navigationManager: NavigationManager = currentNavigationManager(),
    viewModel: EngineSettingViewModel = koinViewModel(),
) {
    val uiState by viewModel.state.collectAsStateWithLifecycle()
    val snackbarHostState = remember { SnackbarHostState() }
    var selectedTab by rememberSaveable { mutableIntStateOf(0) }

    LaunchedEffect(viewModel) {
        viewModel.subscribeLiveEvents()
        viewModel.events.collect { event ->
            val message = when (event) {
                is EngineCockpitEvent.Connected -> getString(RStrings.engine_connected_msg, event.version)
                is EngineCockpitEvent.JobCreated -> getString(RStrings.engine_job_created, event.jobId.take(8), event.status)
                is EngineCockpitEvent.JobUpdated -> getString(RStrings.engine_job_updated, event.jobId.take(8))
                is EngineCockpitEvent.JobRetried -> getString(RStrings.engine_job_retried, event.resetCount)
                is EngineCockpitEvent.JobPardoned -> getString(RStrings.engine_job_pardoned, event.pardonedCount)
                is EngineCockpitEvent.RuleCreated -> getString(RStrings.engine_rule_created, event.ruleValue)
                is EngineCockpitEvent.RuleDeleted -> getString(RStrings.engine_rule_deleted, event.ruleId.take(8))
                is EngineCockpitEvent.RulesReevaluated -> getString(RStrings.engine_rules_reevaluated, event.vetoedCount)
                is EngineCockpitEvent.AccountDeleted -> getString(RStrings.engine_account_deleted, event.accountId.take(8))
                EngineCockpitEvent.InvalidJobParam -> getString(RStrings.engine_invalid_job_param)
                EngineCockpitEvent.InvalidRuleValue -> getString(RStrings.engine_invalid_rule_value)
                is EngineCockpitEvent.ErrorMessage -> event.message
            }
            snackbarHostState.showSnackbar(message)
        }
    }

    val tabs = listOf(
        stringResource(RStrings.engine_tab_connection),
        stringResource(RStrings.engine_tab_jobs),
        stringResource(RStrings.engine_tab_rules),
    )

    Scaffold(
        modifier = modifier,
        snackbarHost = { SnackbarHost(hostState = snackbarHostState) },
        topBar = {
            TopAppBar(
                title = { Text(stringResource(RStrings.engine_cockpit_title)) },
                navigationIcon = {
                    IconButton(
                        onClick = navigationManager::popBackStack,
                        shapes = IconButtonDefaults.shapes(),
                    ) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Rounded.ArrowBack,
                            contentDescription = stringResource(RStrings.back),
                        )
                    }
                },
                actions = {
                    IconButton(
                        onClick = { viewModel.refreshAll(emitConnectedToast = false) },
                        enabled = !uiState.loading,
                        shapes = IconButtonDefaults.shapes(),
                    ) {
                        Icon(
                            imageVector = Icons.Rounded.Refresh,
                            contentDescription = stringResource(RStrings.engine_refresh),
                        )
                    }
                },
            )
        },
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(top = innerPadding.calculateTopPadding()),
        ) {
            PrimaryTabRow(selectedTabIndex = selectedTab) {
                tabs.forEachIndexed { index, label ->
                    Tab(
                        selected = selectedTab == index,
                        onClick = { selectedTab = index },
                        text = { Text(text = label, maxLines = 1) },
                    )
                }
            }
            SettingPageColumn(
                innerPadding = androidx.compose.foundation.layout.PaddingValues(
                    bottom = innerPadding.calculateBottomPadding(),
                ),
            ) {
                when (selectedTab) {
                    0 -> EngineConnectionSection(
                        uiState = uiState,
                        onEnabledChange = viewModel::setEnabled,
                        onDelegateDownloadsChange = viewModel::setDelegateDownloads,
                        onSyncMuteRulesChange = viewModel::setSyncMuteRules,
                        onBaseUrlChange = viewModel::updateBaseUrl,
                        onBearerTokenChange = viewModel::updateBearerToken,
                        onResetDefaultUrl = viewModel::resetDefaultBaseUrl,
                        onSaveAndTest = viewModel::saveAndTestConnection,
                        onDeleteAccount = viewModel::deleteAccount,
                        onOpenAiCuratedFeed = navigationManager::navigateToAiCuratedFeedScreen,
                    )
                    1 -> EngineJobsSection(
                        uiState = uiState,
                        onCreateJob = viewModel::createJob,
                        onPauseJob = viewModel::pauseJob,
                        onResumeJob = viewModel::resumeJob,
                        onCancelJob = viewModel::cancelJob,
                        onRetryJob = viewModel::retryJob,
                        onPardonJob = viewModel::pardonJob,
                        onRefresh = { viewModel.refreshAll(emitConnectedToast = false) },
                    )
                    else -> EngineRulesSection(
                        uiState = uiState,
                        onCreateRule = viewModel::createRule,
                        onDeleteRule = viewModel::deleteRule,
                        onReevaluate = viewModel::reevaluateRules,
                        onRefresh = { viewModel.refreshAll(emitConnectedToast = false) },
                    )
                }
            }
        }
    }
}
