<?php
namespace OPNsense\OPNCell\Api;

use OPNsense\Base\ApiControllerBase;
use OPNsense\Core\Backend;

class DashboardController extends ApiControllerBase
{
    public function metricsAction(): array
    {
        try {
            $data = json_decode((string)(new Backend())->configdRun('opncell dashboardMetrics'), true);
            if (is_array($data) && ($data['status'] ?? '') === 'ok') return $data;
        } catch (\Throwable $error) {
        }
        return ['status'=>'unavailable', 'message'=>gettext('Cellular metrics unavailable')];
    }
}
