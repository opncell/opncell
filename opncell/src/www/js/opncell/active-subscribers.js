/* Live subscriber contexts, restricted to the existing Cellular API privilege. */
$(document).ready(function () {
    $('#active-registration').selectpicker({style:'btn-primary',width:'210px',container:'body'});
    const status=$('#active-subscriber-status');
    const grid=$('#grid-active-subscribers');
    let loading=false;
    let authenticationRequired=false;
    // Normalize only this grid's transport errors. The platform grid clears its
    // overlay on a resolved response, but leaves it behind on rejected requests.
    $.ajaxPrefilter(function (options, original) {
        if (!/\/api\/opncell\/active_subscribers\/search\/?$/.test(new URL(options.url,location.origin).pathname)) return;
        options.timeout=10000;
        options.dataType='json';
        const success=options.success;
        options.error=function (xhr, textStatus) {
            const html=typeof xhr.responseText==='string' && /<(?:!doctype|html)\b/i.test(xhr.responseText);
            authenticationRequired=xhr.status===401 || xhr.status===403 || html;
            let request={};
            try {request=JSON.parse(original.data || '{}');} catch (error) {}
            const message=authenticationRequired
                ? 'Your session has ended or access was denied. Sign in again, then refresh this page.'
                : 'Unable to refresh live subscriber state. Use Refresh to retry.';
            success({status:'unavailable',message:message,rows:[],total:0,current:1,rowCount:request.rowCount || 50});
            loading=false;
        };
    });

    grid.UIBootgrid({
        search:'/api/opncell/active_subscribers/search',
        selection:false,multiSelect:false,rowCount:[25,50,100],
        options:{
            tabulatorOptions:{layout:'fitDataStretch',layoutColumnsOnNewData:true},
            requestHandler:function(request) {request.registration=$('#active-registration').val();return request;},
            responseHandler:function(response) {
                if (response.status==='ok') {
                    const timestamp=new Date(response.observed_at).toISOString().replace('T',' ').replace(/\.\d+Z$/,' UTC');
                    status.text(response.source+' · Registered: '+(response.registered === null ? 'Unknown' : response.registered)+' · Connected: '+response.connected+' · Updated '+timestamp).removeClass('text-danger').addClass('text-muted');
                } else status.text(response.message || 'Live subscriber state unavailable').removeClass('text-muted').addClass('text-danger');
                return response;
            },
            formatters:{
                safe:function(column,row) {return $('<span></span>').text(row[column.id] ?? '—').prop('outerHTML');},
                sessionCount:function(column,row) {return $('<span></span>').css({display:'block',width:'100%','text-align':'center'}).text(row.sessions ?? '—').prop('outerHTML');}
            }
        }
    });
    grid.on('load.rs.jquery.bootgrid',()=>{loading=true;});
    grid.on('loaded.rs.jquery.bootgrid',()=>{loading=false;});
    grid.on('loaderror.rs.jquery.bootgrid',()=>{loading=false;status.text('Unable to refresh live subscriber state').addClass('text-danger');});
    $('#active-registration').on('change',()=>grid.bootgrid('reload'));
    $('a[href="#active-subscribers"]').on('shown.bs.tab',()=>{if(!loading)grid.bootgrid('reload');});
    const timer=setInterval(()=>{
        if (!authenticationRequired && !document.hidden && $('#active-subscribers').hasClass('active') && !loading) grid.bootgrid('reload');
    },15000);
    $(window).on('pagehide',()=>clearInterval(timer));
});
