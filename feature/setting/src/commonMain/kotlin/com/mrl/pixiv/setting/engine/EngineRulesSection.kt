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
import androidx.compose.material.icons.rounded.Delete
import androidx.compose.material.icons.rounded.FilterAlt
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material3.Button
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.FilledTonalButton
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
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.mrl.pixiv.common.data.engine.EngineRuleOut
import com.mrl.pixiv.common.util.RStrings
import com.mrl.pixiv.strings.engine_add_rule
import com.mrl.pixiv.strings.engine_delete
import com.mrl.pixiv.strings.engine_refresh
import com.mrl.pixiv.strings.engine_rule_mode_black
import com.mrl.pixiv.strings.engine_rule_mode_white
import com.mrl.pixiv.strings.engine_rule_reevaluate
import com.mrl.pixiv.strings.engine_rule_scope_account
import com.mrl.pixiv.strings.engine_rule_scope_global
import com.mrl.pixiv.strings.engine_rule_scope_ref_label
import com.mrl.pixiv.strings.engine_rule_scope_target
import com.mrl.pixiv.strings.engine_rule_type_creator
import com.mrl.pixiv.strings.engine_rule_type_keyword
import com.mrl.pixiv.strings.engine_rule_type_tag
import com.mrl.pixiv.strings.engine_rule_value_label
import com.mrl.pixiv.strings.engine_rules_empty
import com.mrl.pixiv.strings.engine_rules_section
import org.jetbrains.compose.resources.stringResource

/** 机械黑/白名单规则管理与回溯重评区块。 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun EngineRulesSection(
    uiState: EngineCockpitUiState,
    onCreateRule: (mode: String, ruleType: String, value: String, scope: String, scopeRef: String) -> Unit,
    onDeleteRule: (String) -> Unit,
    onReevaluate: () -> Unit,
    onRefresh: () -> Unit,
    modifier: Modifier = Modifier,
) {
    var mode by rememberSaveable { mutableStateOf("black") }
    var ruleType by rememberSaveable { mutableStateOf("tag") }
    var scope by rememberSaveable { mutableStateOf("global") }
    var ruleValue by rememberSaveable { mutableStateOf("") }
    var scopeRef by rememberSaveable { mutableStateOf("") }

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
                FlowRow(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    CompactDropdown(
                        label = modeLabel(mode),
                        options = listOf("black", "white"),
                        optionText = { modeLabel(it) },
                        onSelect = { mode = it },
                    )
                    CompactDropdown(
                        label = typeLabel(ruleType),
                        options = listOf("tag", "creator", "keyword"),
                        optionText = { typeLabel(it) },
                        onSelect = { ruleType = it },
                    )
                    CompactDropdown(
                        label = scopeLabel(scope),
                        options = listOf("global", "account", "target"),
                        optionText = { scopeLabel(it) },
                        onSelect = { scope = it },
                    )
                }
                OutlinedTextField(
                    value = ruleValue,
                    onValueChange = { ruleValue = it },
                    modifier = Modifier.fillMaxWidth(),
                    label = { Text(stringResource(RStrings.engine_rule_value_label)) },
                    singleLine = true,
                )
                if (scope != "global") {
                    OutlinedTextField(
                        value = scopeRef,
                        onValueChange = { scopeRef = it },
                        modifier = Modifier.fillMaxWidth(),
                        label = { Text(stringResource(RStrings.engine_rule_scope_ref_label)) },
                        singleLine = true,
                    )
                }
                FlowRow(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    Button(
                        onClick = {
                            onCreateRule(mode, ruleType, ruleValue, scope, scopeRef)
                            ruleValue = ""
                        },
                        enabled = !uiState.busy,
                    ) {
                        Icon(
                            imageVector = Icons.Rounded.Add,
                            contentDescription = null,
                            modifier = Modifier.padding(end = 4.dp),
                        )
                        Text(stringResource(RStrings.engine_add_rule))
                    }
                    FilledTonalButton(
                        onClick = onReevaluate,
                        enabled = !uiState.busy,
                    ) {
                        Icon(
                            imageVector = Icons.Rounded.FilterAlt,
                            contentDescription = null,
                            modifier = Modifier.padding(end = 4.dp),
                        )
                        Text(stringResource(RStrings.engine_rule_reevaluate))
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
            text = stringResource(RStrings.engine_rules_section),
            style = MaterialTheme.typography.titleSmall,
            color = MaterialTheme.colorScheme.primary,
            modifier = Modifier.padding(top = 4.dp, start = 4.dp),
        )
        if (uiState.rules.isEmpty()) {
            ElevatedCard(modifier = Modifier.fillMaxWidth()) {
                Text(
                    text = stringResource(RStrings.engine_rules_empty),
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(16.dp),
                )
            }
        } else {
            uiState.rules.forEach { rule ->
                EngineRuleCard(
                    rule = rule,
                    busy = uiState.busy,
                    onDelete = { onDeleteRule(rule.id) },
                )
            }
        }
    }
}

@Composable
private fun EngineRuleCard(
    rule: EngineRuleOut,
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
                    text = rule.ruleValue,
                    style = MaterialTheme.typography.titleSmall,
                )
                val refSuffix = rule.scopeRef?.takeIf { it.isNotBlank() }?.let { " ($it)" }.orEmpty()
                Text(
                    text = "${modeLabel(rule.mode)} · ${typeLabel(rule.ruleType)} · ${scopeLabel(rule.scope)}$refSuffix",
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

@Composable
private fun CompactDropdown(
    label: String,
    options: List<String>,
    optionText: @Composable (String) -> String,
    onSelect: (String) -> Unit,
    modifier: Modifier = Modifier,
) {
    var expanded by remember { mutableStateOf(false) }
    Box(modifier = modifier) {
        OutlinedButton(onClick = { expanded = true }) {
            Text(text = label)
            Icon(imageVector = Icons.Rounded.ArrowDropDown, contentDescription = null)
        }
        DropdownMenu(
            expanded = expanded,
            onDismissRequest = { expanded = false },
        ) {
            options.forEach { option ->
                DropdownMenuItem(
                    text = { Text(optionText(option)) },
                    onClick = {
                        onSelect(option)
                        expanded = false
                    },
                )
            }
        }
    }
}

@Composable
private fun modeLabel(mode: String): String = when (mode) {
    "white" -> stringResource(RStrings.engine_rule_mode_white)
    else -> stringResource(RStrings.engine_rule_mode_black)
}

@Composable
private fun typeLabel(ruleType: String): String = when (ruleType) {
    "creator" -> stringResource(RStrings.engine_rule_type_creator)
    "keyword" -> stringResource(RStrings.engine_rule_type_keyword)
    else -> stringResource(RStrings.engine_rule_type_tag)
}

@Composable
private fun scopeLabel(scope: String): String = when (scope) {
    "account" -> stringResource(RStrings.engine_rule_scope_account)
    "target" -> stringResource(RStrings.engine_rule_scope_target)
    else -> stringResource(RStrings.engine_rule_scope_global)
}
