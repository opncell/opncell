<?php

namespace OPNsense\OPNCell\Migrations;

use OPNsense\Base\BaseModelMigration;
use OPNsense\Core\Config;

class M1_0_5 extends BaseModelMigration
{
    public function run($model)
    {
        foreach (['sgwu_gtpu' => '127.0.0.6', 'upf_gtpu' => '127.0.0.7'] as $field => $address) {
            if (trim((string)$model->$field) === '') {
                $model->$field = $address;
            }
        }

        // Earlier releases shared a single signaling field between EPC and SA.
        $s1ap = trim((string)$model->s1ap);
        $ngap = trim((string)$model->ngap);
        $stored = Config::getInstance()->object()->OPNsense->opncell->general;
        if (!isset($stored->ngap) && $s1ap !== '' && $s1ap !== '127.0.0.2') {
            $model->ngap = $s1ap;
        } elseif ($ngap === '') {
            $model->ngap = '127.0.0.5';
        }
    }
}
