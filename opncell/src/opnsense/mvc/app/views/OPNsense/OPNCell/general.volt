<script src="/js/opncell/yaml-editor.js?v=55"></script>
<!-- Navigation bar -->
<ul class="nav nav-tabs" data-tabs="tabs" id="maintabs">
    <li class="active"><a data-toggle="tab" href="#networks">{{ lang._('Network') }}</a></li>
    <li id="configTab"><a data-toggle="tab" href="#other-configs">{{ lang._('Configurations') }}</a></li>
    <li id="licenseTab"><a data-toggle="tab" href="#license">{{ lang._('License') }}</a></li>

</ul>

<div class="tab-content content-box tab-content">
    <!-- Network Tab-->
    <div id="networks" class="tab-pane fade in active">
        <div class="content-box" style="padding-bottom: 1.7em;">
            <div class="row __mt">
                <div class="col-md-12 __ml">
                    <b class="__mb">{{ lang._('Select a Network') }}:</b>

                    <form id="networkForm">
                        <div class="btn-group btn-group-s __mb" data-toggle="buttons">
                            <label id="enablefour" class="btn btn-default">
                                <input type="radio" name="network" value="enablefour" data-label="enablefour"/>
                                {{ lang._('4G') }}
                            </label>
                            <label id="enablefiveSA" class="btn btn-default">
                                <input type="radio" name="network" value="enablefiveSA" data-label="enablefiveSA"/>
                                {{ lang._('5G SA') }}
                            </label>
                            <label id="enablefiveNSA" class="btn btn-default">
                                <input type="radio" name="network" value="enablefiveNSA" data-label="enablefiveNSA"/>
                                {{ lang._('5G NSA') }}
                            </label>
                            <label id="enableupf" class="btn btn-default">
                                <input type="radio" name="network" value="enableupf" data-label="enableupf"/>
                                {{ lang._('UPF') }}
                            </label>
                        </div>
                    </form>

                </div>
            </div>
            {{ partial("layout_partials/base_form", ['fields': generalForm, 'id': 'frm_general_settings']) }}

            <div class="col-md-12 __mt">
                <button class="btn btn-primary" id="saveAct_networks" type="button" style="display:none;">
                    <b>{{ lang._('Services') }}</b> <i id="saveAct_networks_progress"></i>
                </button>
                <button class="btn btn-primary" id="applyAct_configs" type="button" disabled>
                    <b>{{ lang._('Apply') }}</b> <i id="applyAct_configs_progress"></i>
                </button>
            </div>
        </div>
    </div>

    <!-- configs Tab -->
    <div id="other-configs" class="tab-pane fade">
        <table id="grid-other-configs" class="table table-condensed table-hover table-striped table-responsive"
               data-editDialog="DialogServiceConfig">
            <thead>
            <tr>
                <th data-column-id="name" data-width="20em" data-order="asc">{{ lang._('Service') }}</th>
                <th data-column-id="PID">{{ lang._('PID') }}</th>
                <th data-column-id="mme_add">{{ lang._('Bind') }}</th>
                <th data-column-id="listening_ports">{{ lang._('Listening on') }}</th>
                <th data-column-id="commands" data-formatter="commands" data-width="10em" data-sortable="false">{{ lang._('Status') }}</th>
            </tr>
            </thead>
            <tbody></tbody>
        </table>
    </div>

    <!--License Tab -->
    <div id="license" class="tab-pane fade">
        <section class="col-xs-11 __mt">
            <p>OPNcell is Copyright &copy; 2023-2026<br>All rights reserved.</p>
            <p>Redistribution and use in source and binary forms, with or without modification, are permitted provided that the following conditions are met:</p>
            <ol>
                <li>Redistributions of source code must retain the above copyright notice, this list of conditions and the following disclaimer.</li>
                <li>Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following disclaimer in the documentation and/or other materials provided with the distribution.</li>
            </ol>
            <p>THIS SOFTWARE IS PROVIDED "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED...</p>
            <p>OPNcell uses <a href="https://github.com/open5gs/open5gs" target="_blank">Open5gs&reg;</a></p>

        </section>
    </div>
</div>

<hr>

{{ partial("layout_partials/base_dialog", ['fields': formDialogEditServiceConfig, 'id': 'DialogServiceConfig', 'label': lang._('Change Server Config:'), 'hasSaveBtn': true])}}

<script>
    $(document).ready(function () {
        let currentNetwork = "";
        let selectedNetwork = "";
        const networkModes = ['enablefour', 'enablefiveSA', 'enablefiveNSA', 'enableupf'];

        function loadNetworkSelection() {
            return $.getJSON("/api/opncell/general/get").done(function (data) {
                const flags = data.general || {};
                const enabled = networkModes.filter(mode => String(flags[mode]) === "1");
                currentNetwork = enabled.length === 1 ? enabled[0] : "";
                if (currentNetwork) {
                    localStorage.setItem('networkName', currentNetwork);
                } else {
                    localStorage.removeItem('networkName');
                }
                showNetworkSelection(currentNetwork);
            });
        }

        mapDataToFormUI({'frm_general_settings': "/api/opncell/general/get"}).done(function (data) {
            formatTokenizersUI();
            $('.selectpicker').selectpicker('refresh');

            const overridesField = document.getElementById('general.yaml_overrides');
            if (overridesField && window.OPNcellYamlEditor) {
                const row = $(overridesField).closest('tr');
                const panel = $('<td colspan="3" style="padding:6px 12px"></td>');
                row.empty().append(panel);
                const heading = $('[id="control_label_general.ue_pool"]').clone(false).removeAttr('id').empty().css({'margin':'0', 'min-height':'32px', 'line-height':'32px'});
                const help = $('<a href="#" id="help_for_general.yaml_overrides" class="showhelp" aria-label="Configuration editor help" aria-expanded="false" aria-controls="yaml-editor-help"><i class="fa fa-info-circle" aria-hidden="true"></i></a>');
                const helpText = $('<div id="yaml-editor-help" class="hidden" data-for="help_for_general.yaml_overrides"></div>').append($('<small></small>').text('Optionally edit the YAML associated with the selected deployment below. Changes are validated and previewed before Apply; only your edits become persistent overrides. Hnet keys are managed on the Hnet page.'));
                help.on('click', function (event) {
                    event.preventDefault();
                    helpText.toggleClass('hidden show');
                });
                const syncHelpState = function () {
                    help.attr('aria-expanded', String(!helpText.hasClass('hidden')));
                };
                const fullHelp = $('#show_all_help_frm_general_settings').hasClass('fa-toggle-on');
                helpText.toggleClass('hidden', !fullHelp).toggleClass('show', fullHelp);
                syncHelpState();
                new MutationObserver(syncHelpState).observe(helpText[0], {attributes:true, attributeFilter:['class']});
                heading.append(help, document.createTextNode(' '), $('<b style="margin-left:2px"></b>').text('Deployment configurations'));
                const editorPanel = $('<div id="deployment-yaml-editor" style="margin-top:8px" hidden></div>');
                const editorToggle = $('<button type="button" class="btn btn-primary btn-sm" aria-expanded="false" aria-controls="deployment-yaml-editor" style="margin-left:12px;font-weight:700"></button>');
                const toggleIcon = $('<i class="fa fa-chevron-right" aria-hidden="true"></i>');
                const toggleLabel = $('<span></span>').text(' Show YAML editor');
                editorToggle.append(toggleIcon, toggleLabel).on('click', function () {
                    const open = editorToggle.attr('aria-expanded') !== 'true';
                    editorToggle.attr('aria-expanded', String(open));
                    editorPanel.prop('hidden', !open);
                    toggleIcon.toggleClass('fa-chevron-right', !open).toggleClass('fa-chevron-down', open);
                    toggleLabel.text(open ? ' Hide YAML editor' : ' Show YAML editor');
                    if (open && combinedYamlEditor) combinedYamlEditor.view.requestMeasure();
                });
                heading.append(editorToggle);
                panel.append(heading, helpText);
                const alignEditorHelp = function () {
                    const reference = $('#frm_general_settings input:visible, #frm_general_settings select:visible').filter(function () {
                        return this.type !== 'radio' && this.type !== 'checkbox' && !$(this).closest(panel).length;
                    }).last();
                    if (!reference.length) return;
                    editorToggle.css('margin-left', '12px');
                    const toggleLeft = reference.offset().left - editorToggle.offset().left + 12;
                    editorToggle.css('margin-left', Math.max(12, toggleLeft) + 'px');
                    const left = reference.offset().left - panel.offset().left - parseFloat(panel.css('padding-left'));
                    helpText.css({'margin-left':Math.max(0, left) + 'px', 'margin-top':'4px', 'margin-bottom':'8px', 'line-height':'normal'});
                };
                alignEditorHelp();
                $(window).on('resize.opncellEditorHelp', alignEditorHelp);
                $('#maintabs a').on('shown.bs.tab', alignEditorHelp);
                panel.append(overridesField);
                $(overridesField).hide();
                panel.append(editorPanel);
                const editorField = document.createElement('textarea');
                editorField.style.width = '100%';
                editorField.setAttribute('aria-label', 'Deployment YAML configurations');
                editorField.disabled = true;
                editorPanel.append(editorField);
                const loading = $('<p role="status"></p>').text('Select a deployment type to load its configurations…').appendTo(editorPanel);
                combinedYamlField = editorField;
                combinedYamlStatus = loading;
                combinedYamlSchemaRequest = $.getJSON('/api/opncell/service/yamlSchema');
                stripeVisibleRows();

            }
            const poolField = $('[id="general.ue_pool"]');
            if (!poolField.val()) {
                ajaxGet('/api/opncell/service/pool', {}, function (result) {
                    if (result.result === 'ok' && !poolField.val()) { poolField.val(result.pool); }
                });
            }
            loadNetworkSelection();
        });

        $('#networkForm input[name="network"]').on('change', function () {
            if (this.checked) {
                selectedNetwork = this.value;
                ShowHideConfigFields(selectedNetwork);
                loadDeploymentYaml(selectedNetwork);
                $("#applyAct_configs").prop('disabled', false);
            }
        });

        function showNetworkSelection(network) {
            selectedNetwork = network;
            selectNetworkRadio(network);
            ShowHideConfigFields(network);
            loadDeploymentYaml(network);
            $("#applyAct_configs").prop('disabled', !network);
        }

        function confirmNetworkChange(newNetwork) {
            const previousNetwork = currentNetwork;

            // Special case: 5G SA requires Hnet configuration first (lives on the Users page)
            if (newNetwork === 'enablefiveSA' && previousNetwork !== 'enablefiveSA') {
                window.location.href = '/ui/opncell/user#hnet';
                return;
            }
            // Normal network change (not 5G SA or switching away from it)
            proceedWithNetworkChange(newNetwork, previousNetwork);
        }

        function proceedWithNetworkChange(newNetwork, previousNetwork) {
            const targetLabel = $('#networkForm input[value="' + newNetwork + '"]').closest('label').text().trim();
            const message = "{{ lang._('Apply the selected topology and restart Open5GS services?') }}" +
                " (" + targetLabel + ")";

            BootstrapDialog.confirm({
                title: 'Confirm Network Change',
                message: message,
                type: BootstrapDialog.TYPE_WARNING,
                btnOKLabel: 'Yes',
                btnCancelLabel: 'No',
                callback: function (result) {
                    if (result) {
                        applyConfigurations(newNetwork);
                    } else {
                        // Revert selection
                        showNetworkSelection(previousNetwork);
                    }
                }
            });
        }

        function selectNetworkRadio(network) {
            $('input[name="network"]').prop('checked', false).closest('label').removeClass('active');
            $('input[name="network"][value="' + network + '"]').prop('checked', true)
                .closest('label').addClass('active');
        }

        let combinedYamlEditor = null, combinedYamlField = null, combinedYamlState = null;
        let combinedYamlStatus = null, combinedYamlSchemaRequest = null, combinedYamlNetwork = null;
        let combinedYamlOriginal = null, combinedYamlLoad = 0;
        const combinedYamlDrafts = {};

        function loadDeploymentYaml(network) {
            if (!combinedYamlField || !network || network === combinedYamlNetwork) return;
            if (combinedYamlNetwork && combinedYamlState) {
                combinedYamlDrafts[combinedYamlNetwork] = {text:combinedYamlField.value, state:combinedYamlState, original:combinedYamlOriginal};
            }
            combinedYamlNetwork = null;
            combinedYamlState = null;
            const generation = ++combinedYamlLoad;
            combinedYamlStatus.text('Loading configurations for the selected deployment…').show();
            const cached = combinedYamlDrafts[network];
            const source = cached ? $.Deferred().resolve([{result:'ok', ...cached}, 'success']).promise() : $.getJSON('/api/opncell/service/currentYaml/' + network);
            $.when(combinedYamlSchemaRequest, source).done(function (schemaResponse, currentResponse) {
                if (generation !== combinedYamlLoad || selectedNetwork !== network) return;
                const schema = schemaResponse[0], current = currentResponse[0];
                if (schema.result !== 'ok' || current.result !== 'ok') {
                    combinedYamlStatus.text(current.message || 'Could not load deployment configurations. Select the deployment again to retry.');
                    return;
                }
                if (combinedYamlEditor) combinedYamlEditor.destroy();
                combinedYamlField.value = current.text;
                combinedYamlField.disabled = false;
                combinedYamlOriginal = current.original === undefined ? current.text : current.original;
                combinedYamlEditor = window.OPNcellYamlEditor(combinedYamlField, schema.schema, function (text) {
                    return ajaxCall('/api/opncell/service/validateYaml', {text:text}, null);
                }, combinedYamlOriginal);
                combinedYamlNetwork = network;
                combinedYamlState = current.state;
                combinedYamlStatus.hide();
            }).fail(function () {
                if (generation === combinedYamlLoad) combinedYamlStatus.text('Could not load deployment configurations. Select the deployment again to retry.');
            });
        }

        function applyConfigurations(targetNetwork) {
            if (!combinedYamlEditor || !combinedYamlState || combinedYamlNetwork !== targetNetwork) {
                BootstrapDialog.alert('Wait for the selected deployment configurations to load before applying.');
                return;
            }
            ajaxCall('/api/opncell/service/editorChanges', {text: combinedYamlField.value, state: combinedYamlState, network: targetNetwork}, function (result) {
                if (result.result !== 'ok') {
                    BootstrapDialog.alert(result.message || 'Could not validate configuration edits');
                    return;
                }
                $('[id="general.yaml_overrides"]').val(result.overrides);
                applyConvertedConfigurations(targetNetwork);
            });
        }

        function applyConvertedConfigurations(targetNetwork) {


            saveFormToEndpoint("/api/opncell/service/set/" + targetNetwork, 'frm_general_settings', function (data) {
                if (data.result !== "saved") {
                    if (data.message) {
                        BootstrapDialog.alert(data.message);
                    }
                    return;
                }

                $("#applyAct_configs").prop('disabled', true);
                $("#applyAct_configs_progress").addClass("fa fa-spinner fa-pulse");
                ajaxCall('/api/opncell/service/preview/' + targetNetwork, {}, function (preview) {
                    if (preview.result !== 'preview') {
                        $("#applyAct_configs_progress").removeClass("fa fa-spinner fa-pulse");
                        $("#applyAct_configs").prop('disabled', false);
                        BootstrapDialog.alert(preview.message || "{{ lang._('Could not preview configuration') }}");
                        return;
                    }
                    const panel = $('<div></div>');
                    panel.append($('<p></p>').text("{{ lang._('Review the proposed YAML and EPC endpoint changes. Applying restarts cellular services and interrupts active data sessions. Firewall/NAT rules and external routes referencing the old pool must be reviewed separately.') }}"));
                    panel.append($('<pre style="max-height:360px;overflow:auto;white-space:pre-wrap"></pre>').text(preview.diff));
                    if (preview.warnings && preview.warnings.length) {
                        const warnings = $('<ul class="text-warning"></ul>');
                        preview.warnings.forEach(function (warning) {
                            warnings.append($('<li></li>').text(warning.path.join('.') + ': ' + warning.message));
                        });
                        panel.append(warnings);
                    }
                    BootstrapDialog.confirm({title: "{{ lang._('Preview cellular configuration') }}", message: panel,
                        callback: function (confirmed) {
                            if (!confirmed) {
                                $("#applyAct_configs_progress").removeClass("fa fa-spinner fa-pulse");
                                $("#applyAct_configs").prop('disabled', false);
                                return;
                            }
                ajaxCall("/api/opncell/service/reconfigureAct/" + targetNetwork, {state: preview.state}, function (result) {
                    $("#applyAct_configs_progress").removeClass("fa fa-spinner fa-pulse");
                    $("#applyAct_configs").prop('disabled', false);
                    updateServiceControlUI('opncell');
                    $("#grid-other-configs").bootgrid('reload');
                    if (result.result === "applied") {
                        window.location.hash = 'other-configs';
                        window.location.reload();
                    } else {
                        showNetworkSelection(currentNetwork);
                        BootstrapDialog.alert(result.message || "{{ lang._('Could not apply network configuration') }}");
                    }
                });
                        }
                    });
                });
            });
        }


        function stripeVisibleRows() {
            const table = $('#frm_general_settings table.table-striped').first();
            let shade = table.find('tbody > tr').first().children('td').first().css('background-color');
            if (!shade || shade === 'transparent' || shade === 'rgba(0, 0, 0, 0)' || shade === 'rgb(255, 255, 255)') shade = '#f9f9f9';
            table.find('tbody > tr[id^="row_general."]').filter(':visible').each(function (index) {
                $(this).children('td').css('background-color', index % 2 === 1 ? shade : '#fff');
            });
        }

        function ShowHideConfigFields(network) {
            const allRows = [
                'general.configs', 'general.plmnid_mcc', 'general.plmnid_mnc', 'general.tac',
                'general.networkname', 'general.sst', 'general.ue', 'general.peer',
                'general.dns', 'general.ca', 'general.enablemetrics',
                'general.metricsaddress', 'general.metricsport'
            ];

            // Hide all by default
            allRows.forEach(row => $(`tr[id="row_${row}"]`).addClass('hidden'));

            const usesEpc = network === 'enablefour' || network === 'enablefiveNSA';
            $('[id="row_general.sgwu_gtpu"]').toggleClass('hidden', !usesEpc);
            const usesSa = network === 'enablefiveSA';
            $('[id="row_general.upf_gtpu"]').toggleClass('hidden', !usesSa && network !== 'enableupf');
            $('[id="row_general.sst"]').toggleClass('hidden', !usesSa);
            $('[id="row_general.s1ap"]').toggleClass('hidden', !usesEpc && !usesSa);
            const signalingLabels = {
                enablefour: "{{ lang._('S1 Bind Address') }}",
                enablefiveSA: "{{ lang._('N2 Bind Address') }}",
                enablefiveNSA: "{{ lang._('S1 Bind Address') }}"
            };
            const signalingLabel = signalingLabels[network] || "{{ lang._('S1 Bind Address') }}";
            $('[id="control_label_general.s1ap"] > b').text(signalingLabel);
            $('[id="general.s1ap"]').attr('aria-label', signalingLabel);
            if (!network) { stripeVisibleRows(); return; }

            // Show common fields
            const commonFields = ['general.configs', 'general.plmnid_mcc', 'general.plmnid_mnc', 'general.tac',
                'general.networkname', 'general.ue', 'general.peer',
                'general.dns', 'general.ca'];
            commonFields.forEach(row => $(`tr[id="row_${row}"]`).removeClass('hidden'));

            // Network-specific visibility
            if (network === 'enableupf') {
                // Hide most fields for UPF only mode
                ['general.configs', 'general.plmnid_mcc', 'general.plmnid_mnc', 'general.tac',
                    'general.networkname', 'general.sst', 'general.dns', 'general.ca'].forEach(row => {
                    $(`tr[id="row_${row}"]`).addClass('hidden');
                });
            }
            stripeVisibleRows();
        }


        ShowHideConfigFields(currentNetwork);
        $("#applyAct_configs").on('click', function () {
            if (selectedNetwork) {
                confirmNetworkChange(selectedNetwork);
            }
        });

        const noEditServices = ['mongod'];

        let gridOtherConfigs = $("#grid-other-configs").UIBootgrid({
            ajax: true,
            selection: true,
            multiSelect: true,
            rowCount: [10, 25, 50, 100, 500, 1000],
            toggle:false,
            footer:false,
            search: '/api/opncell/general/startedServices',
            options: {
                formatters: {
                    "commands": function (column, row) {
                        const isRunning = row.status === "running";
                        const isStopped = row.status === "stopped" || row.PID === "Stopped";
                        const isDisabled = row.status === "disabled";
                        const canEdit = !noEditServices.includes(row.serviceName);
                        if (isRunning) {
                            if (canEdit) {
                                return "<button type=\"button\" title=\"{{ lang._('start service') }}\" class=\"btn btn-xs btn-default label label-opnsense label-opnsense-sm label-success command-start\" data-row-id=\"" + row.uuid + "\" data-row-service=\"" + row.serviceName + "\"><span class=\"fa fa-play fa-fw\"></span></button> " +
                                    "<button type=\"button\" title=\"{{ lang._('Restart service') }}\" class=\"btn btn-xs btn-default command-restart\" data-row-id=\"" + row.uuid + "\" data-row-service=\"" + row.serviceName + "\"><span class=\"fa fa-repeat fa-fw\"></span></button>" +
                                    "<button type=\"button\" title=\"{{ lang._('Stop service') }}\" class=\"btn btn-xs btn-default command-stop\" data-row-id=\"" + row.uuid + "\" data-row-service=\"" + row.serviceName + "\"><span class=\"fa fa-stop fa-fw\"></span></button>" +
                                    "<button type=\"button\" title=\"{{ lang._('Log file') }}\" class=\"btn btn-xs btn-default command-logfile\" data-row-id=\"" + row.uuid + "\" data-row-service=\"" + row.serviceName + "\"><span class=\"fa fa-eye fa-fw\"></span></button>" +
                                    "<button type=\"button\" title=\"{{ lang._('Edit Config') }}\" class=\"btn btn-xs btn-default command-editConfig\" data-row-pid=\"" + row.PID + "\" data-row-service=\"" + row.serviceName + "\"><span class=\"fa fa-pencil fa-fw\"></span></button>";
                            } else {
                                return "<button type=\"button\" title=\"{{ lang._('start service') }}\" class=\"btn btn-xs btn-default label label-opnsense label-opnsense-sm label-success command-start\" data-row-id=\"" + row.uuid + "\" data-row-service=\"" + row.serviceName + "\"><span class=\"fa fa-play fa-fw\"></span></button> " +
                                    "<button type=\"button\" title=\"{{ lang._('Restart service') }}\" class=\"btn btn-xs btn-default command-restart\" data-row-id=\"" + row.uuid + "\" data-row-service=\"" + row.serviceName + "\"><span class=\"fa fa-repeat fa-fw\"></span></button>" +
                                    "<button type=\"button\" title=\"{{ lang._('Stop service') }}\" class=\"btn btn-xs btn-default command-stop\" data-row-id=\"" + row.uuid + "\" data-row-service=\"" + row.serviceName + "\"><span class=\"fa fa-stop fa-fw\"></span></button>" +
                                    "<button type=\"button\" title=\"{{ lang._('Log file') }}\" class=\"btn btn-xs btn-default command-logfile\" data-row-id=\"" + row.uuid + "\" data-row-service=\"" + row.serviceName + "\"><span class=\"fa fa-eye fa-fw\"></span></button>";
                            }

                        } else if (isStopped || isDisabled ) {
                            if (canEdit) {
                                return "<button type=\"button\" title=\"{{ lang._('Start service') }}\" class=\"btn btn-xs btn-default label label-opnsense label-opnsense-sm label-danger command-start\" data-row-id=\"" + row.uuid + "\" data-row-service=\"" + row.serviceName + "\"><span class=\"fa fa-play fa-fw\"></span></button> " +
                                    "<button type=\"button\" title=\"{{ lang._('Stop') }}\" class=\"btn btn-xs btn-default command-stop\" data-row-id=\"" + row.uuid + "\" data-row-service=\"" + row.serviceName + "\"><span class=\"fa fa-stop fa-fw\"></span></button>" +
                                    "<button type=\"button\" title=\"{{ lang._('Log file') }}\" class=\"btn btn-xs btn-default command-logfile\" data-row-id=\"" + row.uuid + "\" data-row-service=\"" + row.serviceName + "\"><span class=\"fa fa-eye fa-fw\"></span></button>" +
                                    "<button type=\"button\" title=\"{{ lang._('Edit Config') }}\" class=\"btn btn-xs btn-default command-editConfig\" data-row-pid=\"" + row.PID + "\" data-row-service=\"" + row.serviceName + "\"><span class=\"fa fa-pencil fa-fw\"></span></button>";

                            } else {
                                return "<button type=\"button\" title=\"{{ lang._('Start service') }}\" class=\"btn btn-xs btn-default label label-opnsense label-opnsense-sm label-danger command-start\" data-row-id=\"" + row.uuid + "\" data-row-service=\"" + row.serviceName + "\"><span class=\"fa fa-play fa-fw\"></span></button> " +
                                    "<button type=\"button\" title=\"{{ lang._('Stop') }}\" class=\"btn btn-xs btn-default command-stop\" data-row-id=\"" + row.uuid + "\" data-row-service=\"" + row.serviceName + "\"><span class=\"fa fa-stop fa-fw\"></span></button>" +
                                    "<button type=\"button\" title=\"{{ lang._('Log file') }}\" class=\"btn btn-xs btn-default command-logfile\" data-row-id=\"" + row.uuid + "\" data-row-service=\"" + row.serviceName + "\"><span class=\"fa fa-eye fa-fw\"></span></button>";
                            }

                        } else if (row.status === "unknown") {
                            return "<button type=\"button\" title=\"{{ lang._('start service') }}\" class=\"btn btn-xs btn-default label label-opnsense label-opnsense-sm label-success command-start\" data-row-id=\"" + row.uuid + "\" data-row-service=\"" + row.serviceName + "\"><span class=\"fa fa-play fa-fw\"></span></button> " +
                                "<button type=\"button\" title=\"{{ lang._('Restart service') }}\" class=\"btn btn-xs btn-default command-restart\" data-row-id=\"" + row.uuid + "\" data-row-service=\"" + row.serviceName + "\"><span class=\"fa fa-repeat fa-fw\"></span></button>" +
                                "<button type=\"button\" title=\"{{ lang._('Stop service') }}\" class=\"btn btn-xs btn-default command-stop\" data-row-id=\"" + row.uuid + "\" data-row-service=\"" + row.serviceName + "\"><span class=\"fa fa-stop fa-fw\"></span></button>";
                            // "<button type=\"button\" title=\"{{ lang._('Edit Config') }}\" class=\"btn btn-xs btn-default command-editConfig\" data-row-pid=\"" + row.PID + "\" data-row-service=\"" + row.serviceName + "\"><span class=\"fa fa-pencil fa-fw\"></span></button>";

                        }
                    },
                },
            },
        })

        gridOtherConfigs.on("loaded.rs.jquery.bootgrid", function () {
            $(this).find(".command-editConfig").off('click');
            $(this).find(".command-enable-selected").remove()
            $(this).find(".command-disable-selected").remove()
            // Start
            $(this).find(".command-start").on('click', function () {
                serviceAction('start', $(this).data('row-service'));
            });

            // Restart
            $(this).find(".command-restart").off('click').on('click', function () {
                serviceAction('restart', $(this).data('row-service'));
            });

            // Stop
            $(this).find(".command-stop").off('click').on('click', function () {
                serviceAction('stop', $(this).data('row-service'));
            });

            // Log
            $(this).find(".command-logfile").off('click').on('click', function () {
                const serviceName = $(this).data("row-service");
                window.location.href = "/ui/opncell/log/index/" + encodeURIComponent(serviceName);
            });

            // Edit Config
            $(this).find(".command-editConfig").off('click').on('click', function () {
                const service = $(this).data('row-service');
                const pid = $(this).data('row-pid');
                editServiceConfig(service, pid);
            });
        });

        function serviceAction(action, serviceName) {
            const title = action === 'start' ? 'Starting Service' :
                action === 'restart' ? 'Restarting Service' : 'Stopping Service';
            console.log(action)
            BootstrapDialog.show({
                type: BootstrapDialog.TYPE_INFO,
                title: `{{ lang._('${title}') }}`,
                onshow: function (dialog) {
                    dialog.getModalBody().html(`<div style="padding:15px;">${title} in progress... <i class="fa fa-cog fa-spin"></i></div>`);

                    ajaxCall(url = `/api/opncell/service/${action}/${serviceName}`, sendData = {}, callback = function (data, status) {
                        // console.log(status)
                        console.log(data)

                        if (status !== 'success' || !data || data.response !== 'OK') {
                            const message = data && data.message ||
                                "{{ lang._('The service operation was not confirmed. Check its diagnostic log.') }}";
                            dialog.getModalBody().empty().append($("<div>").css("padding", "15px").text(message));
                        } else {
                            dialog.close();
                        }

                        $("#grid-other-configs").bootgrid('reload');
                        updateServiceControlUI('opncell');
                        // setTimeout(serviceWait, 45000);
                    });

                }
            });
        }

        function editServiceConfig(service, pid) {
            const save = $("#btn_DialogServiceConfig_save");
            const address = $('#addr');
            const debug = $('#debug_logging');
            const restart = $('#restart_daemon');
            save.prop('disabled', true).off('click');
            address.val('').prop('disabled', true);
            debug.prop('checked', false).prop('disabled', true);
            restart.prop('checked', false);
            let notice = $('#daemon-settings-notice');
            if (!notice.length) notice = $('<div id="daemon-settings-notice"></div>').css({'padding':'12px 15px','margin-bottom':'10px','border-bottom':'1px solid #eee'}).prependTo('#DialogServiceConfig .modal-body');
            notice.text('Loading settings…');
            $('#DialogServiceConfig').modal({backdrop: 'static', keyboard: false});
            $.getJSON('/api/opncell/general/getServerConfig/' + encodeURIComponent(service)).done(function (settings) {
                if (settings.result !== 'ok') {
                    BootstrapDialog.alert(settings.message || 'Unable to read daemon settings');
                    return;
                }
                notice.empty().append(
                    $('<div></div>').append($('<strong></strong>').text(service), document.createTextNode(' · Configured logging level: '), $('<strong></strong>').text(settings.level)),
                    $('<small class="text-muted"></small>').css({'display':'block','margin-top':'4px'}).text('Changes take effect after restarting this daemon. Restart now is optional.')
                );
                address.val(settings.address || '').prop('disabled', !settings.bind_editable);
                debug.prop('checked', settings.debug_logging).prop('disabled', false);
                save.prop('disabled', false).on('click', function () {
                    const params = [service, pid, settings.bind_editable ? address.val() : ''].map(encodeURIComponent).join(',');
                    const payload = {debug_logging:debug.is(':checked') ? '1':'0', restart:restart.is(':checked') ? '1':'0', state:settings.state};
                    save.prop('disabled',true);
                    ajaxCall('/api/opncell/general/editServerConfig/' + params, payload, function (data) {
                        save.prop('disabled',false);
                        if (data.result !== 'saved') {
                            BootstrapDialog.alert(data.message || 'Could not save daemon settings');
                            return;
                        }
                        $('#DialogServiceConfig').modal('hide');
                        gridOtherConfigs.bootgrid('reload');
                        if (combinedYamlNetwork && combinedYamlField.value === combinedYamlOriginal) {
                            delete combinedYamlDrafts[combinedYamlNetwork];
                            const network = combinedYamlNetwork;
                            combinedYamlNetwork = null;
                            combinedYamlState = null;
                            loadDeploymentYaml(network);
                        }
                        BootstrapDialog.alert(data.message);
                    });
                });
            }).fail(function () { BootstrapDialog.alert('Unable to read daemon settings'); });
        }

        $('#configTab').on('click', () => gridOtherConfigs.bootgrid('reload'));

        if (window.location.hash) {
            $('a[href="' + window.location.hash + '"]').tab('show');
        }
        $('.nav-tabs a').on('shown.bs.tab', function (e) {
            stripeVisibleRows();
            history.pushState(null, null, e.target.hash);
        });
    });
</script>
