/* OPNcell read-only cellular KPIs and daemon memory. */
export default class Cellular extends BaseWidget {
    constructor(config) {
        super(config);
        this.tickTimeout = 15;
    }

    getGridOptions() { return {sizeToContent:650}; }

    getMarkup() {
        this.container = $('<div class="cellular-widget"></div>').attr('id',this.id+'-cellular')
            .css({'padding':'0 12px 8px','text-align':'left','box-sizing':'border-box'});
        this.summary = $('<table class="cellular-summary table table-condensed table-striped"><tbody></tbody></table>');
        this.message = $('<small class="cellular-message text-muted"></small>')
            .css({'display':'block','text-align':'left','margin':'10px 0 0','padding':'0 5px'});
        const resourceId=this.id+'-resources';
        this.resourceToggle=$('<button type="button" class="cellular-resource-toggle btn btn-primary btn-sm" aria-expanded="false"></button>')
            .attr('aria-controls',resourceId).text(this.translations.showresources).css('min-width','180px');
        this.memory = $('<div class="cellular-resources" hidden></div>').attr('id',resourceId);
        this.memoryTable = $('<table class="cellular-memory table table-condensed table-striped"><thead><tr></tr></thead><tbody></tbody></table>');
        for (const [index,label] of [this.translations.daemon,this.translations.state,this.translations.cpu,this.translations.resident].entries()) {
            this.memoryTable.find('thead tr').append($('<th></th>').text(label)
                .css({'text-align':index > 1 ? 'right':'left','white-space':'nowrap'}));
        }
        this.memoryTable.css({'table-layout':'auto','width':'100%'});
        this.memory.append(this.memoryTable, $('<small class="text-muted"></small>').text(this.translations.rsshelp));
        const resourceControls=$('<div></div>').css({'display':'flex','justify-content':'flex-start','margin':'8px 0 12px','padding':'0 5px'}).append(this.resourceToggle);
        this.container.append($('<style></style>').text(`
            @keyframes cellular-failed-pulse { 50% { opacity: .35; } }
            .cellular-widget .cellular-failed { animation: cellular-failed-pulse 2s ease-in-out infinite; }
            @media (prefers-reduced-motion: reduce) { .cellular-widget .cellular-failed { animation: none; } }
        `));
        this.container.append(this.summary, resourceControls, this.memory, this.message);
        return this.container;
    }

    async onMarkupRendered() {
        // The dashboard serializes markup before mounting; use the live nodes.
        this.container = $(document.getElementById(this.id+'-cellular'));
        this.summary = this.container.find('.cellular-summary');
        this.memoryTable = this.container.find('.cellular-memory');
        this.message = this.container.find('.cellular-message');
        this.container.find('.cellular-resource-toggle').on('click', (event) => {
            const button=$(event.currentTarget);
            const open=button.attr('aria-expanded')!=='true';
            button.attr('aria-expanded',String(open)).text(open ? this.translations.hideresources : this.translations.showresources);
            this.container.find('.cellular-resources').prop('hidden',!open);
            this.config?.callbacks?.updateGrid?.();
        });
    }

    addRow(label,value,help='') {
        const row=$('<tr></tr>').append(
            $('<th scope="row"></th>').text(label).attr('title',help).css('white-space','nowrap'),
            $('<td class="text-right"></td>').text(value === null ? this.translations.unavailable : value).css('white-space','nowrap')
        );
        this.summary.find('tbody').append(row);
        return row;
    }

    gauge(data,scope,name) {
        const rows=data.metrics?.[scope]?.gauges?.[name];
        return data.metrics?.[scope]?.status === 'ok' && rows?.length === 1 && Object.keys(rows[0].labels).length === 0 ? rows[0].value : null;
    }

    bytes(value) { return value === null ? '—' : (value / 1048576).toFixed(1)+' MiB'; }

    async onWidgetTick() {
        try {
            const data = await this.ajaxCall('/api/opncell/dashboard/metrics');
            this.summary.find('tbody').empty();
            this.memoryTable.find('tbody').empty();
            if (data?.status !== 'ok') throw new Error('unavailable');
            const deployments={enablefour:'4G',enablefiveNSA:'5G NSA',enablefiveSA:'5G SA',enableupf:'UPF'};
            this.addRow(this.translations.deployment, deployments[data.network] || this.translations.unconfigured);
            if (data.network === 'enablefiveSA') this.addRow(this.translations.radios,this.gauge(data,'amf','gnb'));
            else if (['enablefour','enablefiveNSA'].includes(data.network)) this.addRow(this.translations.radios,this.gauge(data,'mme','enb'));
            if (data.network === 'enablefiveSA') {
                this.addRow(this.translations.connected,this.gauge(data,'amf','ran_ue'));
                this.addRow(this.translations.sessions,this.gauge(data,'amf','amf_session'));
            } else if (['enablefour','enablefiveNSA'].includes(data.network)) {
                this.addRow(this.translations.connected,this.gauge(data,'mme','enb_ue'));
                this.addRow(this.translations.sessions,this.gauge(data,'mme','mme_session'));
            }
            if (data.metrics?.smf) {
                this.addRow(this.translations.sessiondevices,this.gauge(data,'smf','ues_active'));
            }
            if (data.metrics?.upf) this.addRow(this.translations.upfsessions,this.gauge(data,'upf','fivegs_upffunction_upf_sessionnbr'));
            const cpuHelp=this.translations.cpuhelp + (Number.isFinite(data.cpu_sample_seconds) ? ' · '+data.cpu_sample_seconds.toFixed(1)+' s' : '');
            const cpuPending=data.cpu_status === 'unavailable' ? this.translations.unavailable : this.translations.sampling;
            for (const daemon of data.daemons || []) {
                this.memoryTable.find('tbody').append($('<tr></tr>').append(
                    $('<td></td>').text(daemon.name).css({'white-space':'nowrap','text-align':'left'}),
                    $('<td></td>').text(daemon.running ? this.translations.running : this.translations.stopped)
                        .addClass(daemon.running ? 'text-success':'text-muted').css({'text-align':'left','white-space':'nowrap'}),
                    $('<td class="text-right"></td>').text(Number.isFinite(daemon.cpu_percent) ? daemon.cpu_percent.toFixed(2)+'%' : (daemon.running ? cpuPending : '—')).attr('title',cpuHelp),
                    $('<td class="text-right"></td>').text(this.bytes(daemon.rss_bytes))
                ));
            }
            this.addRow(this.translations.cpusum,Number.isFinite(data.cpu_sum_percent) ? data.cpu_sum_percent.toFixed(2)+'%' : cpuPending,cpuHelp);
            this.addRow(this.translations.memorysum,this.bytes(data.rss_sum_bytes),this.translations.rsshelp);
            const failures=Number.isInteger(data.failed_daemons) ? data.failed_daemons : null;
            const health=this.addRow(this.translations.failed,failures,(data.failed_daemon_names || []).join(', ') || this.translations.failedhelp);
            if (failures !== null) health.find('td').addClass(failures > 0 ? 'text-danger cellular-failed':'text-success').css('font-weight','700');
            const utc=new Date(data.collected_at).toISOString().replace('T',' ').replace(/\.\d+Z$/,' UTC');
            this.message.text(this.translations.updated+' '+utc);
        } catch (error) {
            this.summary.find('tbody').empty();
            this.memoryTable.find('tbody').empty();
            this.message.text(this.translations.refreshfailed);
        }
    }
}
