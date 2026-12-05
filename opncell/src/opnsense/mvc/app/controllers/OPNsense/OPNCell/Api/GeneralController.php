<?php

/*

 * Copyright (C) 2023 Digital Solutions
 * Copyright (C) 2023 Wire Labs
 * All rights reserved.
 *
 * Redistribution and use in source and binary forms, with or without
 * modification, are permitted provided that the following conditions are met:
 *
 * 1. Redistributions of source code must retain the above copyright notice,
 *    this list of conditions and the following disclaimer.
 *
 * 2. Redistributions in binary form must reproduce the above copyright
 *    notice, this list of conditions and the following disclaimer in the
 *    documentation and/or other materials provided with the distribution.
 *
 * THIS SOFTWARE IS PROVIDED ``AS IS'' AND ANY EXPRESS OR IMPLIED WARRANTIES,
 * INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY
 * AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE
 * AUTHOR BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY,
 * OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
 * SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
 * INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
 * CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
 * ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
 * POSSIBILITY OF SUCH DAMAGE.
 */

namespace OPNsense\OPNCell\Api;

use OPNsense\Base\BaseModel;
use OPNsense\Base\UserException;
use OPNsense\OPNCell\ServiceNames;
use OPNsense\Core\Backend;


use OPNsense\Mvc\Request;
use OPNsense\OPNCell\Opncell;
use OPNsense\OPNCell\User;
use OPNsense\OPNCell\General;
use OPNsense\Base\UIModelGrid;
use OPNsense\Base\ApiMutableModelControllerBase;
use Phalcon\Exception;
use Phalcon\Messages\Message;
use ReflectionException;

header("Access-Control-Allow-Origin: *");
class GeneralController extends ApiMutableModelControllerBase
{

    protected static $internalModelName = 'opncell';
    protected static $internalModelClass = '\OPNsense\OPNCell\Opncell';
    public Request $request;
//
    /**
     * @throws ReflectionException
     */
    public function getAction()
    {
        $result = array();
//            $mdlGeneral = $this->getModel();
            $mdlGeneral = new General();
            $result['general'] = $mdlGeneral->getNodes();
            return $result;
    }

    public function getUserAction(): array
    {
        $result = array();
        $this->request = new Request();
        if ($this->request->isGet()) {
            $mdlUser = new  User();
            $result['user'] = $mdlUser->getNodes();
        }
        return $result;
    }
    public function statusAction($serviceName)
    {
        $topic = ServiceNames::topic($serviceName);
        if ($topic === null) {
            return 'unknown';
        }
        $backend = new Backend();
        $model = new Opncell();
        try {
            $response = (string)$backend->configdRun($topic . ' status');
            $node = 'enable' . $topic;
            if (strpos($response, "not running") !== false) {
                if ($topic === 'mongod') {
                    $status = "stopped";
                } else {
                    $status = ($model->$node->__toString() == 1) ? "stopped" : "disabled";
                }
            } elseif (strpos($response, "is running") !== false) {
                $status = "running";
            } else {
                $status = "unknown";
            }
            return  $status ;
        } catch (Exception $e) {
            return "error: " . $e->getMessage();
        }
    }

    public function getServerConfigAction($service): array
    {
        $topic = ServiceNames::topic($service);
        if ($topic === null || $topic === 'mongod') return ['result'=>'failed','message'=>'Unsupported Open5GS daemon'];
        return json_decode((string)(new Backend())->configdpRun('opncell editServerConf',
            [json_encode(['operation'=>'read','server'=>$topic])]), true)
            ?? ['result'=>'failed','message'=>'Unable to read service configuration'];
    }

    public function editServerConfigAction($params): array
    {
        $request = new Request();
        if (!$request->isPost()) return ['result'=>'failed','message'=>'POST required'];
        $this->throwReadOnly();
        $parts = explode(',', $params);
        $topic = ServiceNames::topic($parts[0] ?? '');
        if (count($parts) !== 3 || $topic === null || $topic === 'mongod') {
            return ['result'=>'failed','message'=>'Invalid cellular service'];
        }
        $debug = $request->getPost('debug_logging', null, null);
        $restart = $request->getPost('restart', null, '0');
        if (!in_array($debug, ['0','1',0,1], true) || !in_array($restart, ['0','1',0,1], true)) {
            return ['result'=>'failed','message'=>'Explicit debug and restart selections required'];
        }
        $config = \OPNsense\Core\Config::getInstance();
        $config->lock();
        $model = new General();
        $previous = (string)$model->daemon_logging;
        $levels = json_decode($previous ?: '{}', true);
        if (!is_array($levels)) return ['result'=>'failed','message'=>'Invalid saved daemon logging settings'];
        $expected = $request->getPost('state', null, '');
        if (!is_string($expected) || !preg_match('/^[a-f0-9]{64}$/D', $expected)) {
            return ['result'=>'failed','message'=>'Reopen the daemon settings before saving'];
        }
        $level = (string)$debug === '1' ? 'debug' : 'info';
        $levels[substr($topic,0,-1)] = $level;
        $backend = new Backend();
        $settings = ['server'=>$topic,'level'=>$level,'expected'=>$expected];
        if ($parts[2] !== '') $settings['ip'] = $parts[2];
        $result = json_decode((string)$backend->configdpRun('opncell editServerConf',[json_encode($settings)]),true);
        if (($result['result'] ?? '') !== 'saved') return $result ?? ['result'=>'failed','message'=>'Unable to save service settings'];
        try {
            $model->daemon_logging = json_encode($levels, JSON_THROW_ON_ERROR);
            $model->serializeToConfig();
            $config->save();
        } catch (\Throwable $error) {
            if (isset($result['transaction'])) $backend->configdpRun('opncell editServerConf',
                [json_encode(['operation'=>'rollback','transaction'=>$result['transaction']])]);
            $model->daemon_logging = $previous;
            $model->serializeToConfig();
            return ['result'=>'failed','message'=>'Could not persist settings; YAML restored'];
        }
        if ((string)$restart === '1') {
            $response = trim((string)$backend->configdRun($topic.' restart'));
            $status = (string)$backend->configdRun($topic.' status');
            if ($response !== 'OK' || !str_contains($status,'is running')) {
                return ['result'=>'saved','restart_required'=>true,'message'=>'Settings saved, but restart failed. Check the daemon log.'];
            }
            return ['result'=>'saved','restart_required'=>false,'message'=>'Settings saved and this daemon restarted.'];
        }
        return ['result'=>'saved','restart_required'=>true,'message'=>'Settings saved. Restart this daemon to apply the bind address and logging level.'];
    }

    private array $bindAddress = [
        'hssd' => '127.0.0.8',
        'mongod' => '127.0.0.1',
        'sgwcd' => '127.0.0.3',
        'pcrfd' => '127.0.0.9',
    ];

    /**
     * @throws \Exception
     */
    public function getProcessNamesAction($network): array
    {
        $result = array();
        $backend = new Backend();
        $net['network'] = $network;
        $values = json_encode($net);
        $response = $backend->configdpRun("opncell processNames", array($values));
        $data = json_decode((string)$response, true);

        if ($data != null) {
            foreach ($data as $index => $process) {
                $topic = ServiceNames::topic($process['Name'] . 'd');
                if ($topic !== null) {
                    $result[] = $this->formatProcessData($index, $process, $topic);
                }
            }
        }

        return $result;
    }

    private function formatProcessData($index, $process, string $topic): array
    {
        $item = [];
        $item['uuid'] = $index;
        $serviceName = ServiceNames::canonical($topic);
        $item['status'] = $this->statusAction($serviceName);
        $item['serviceName'] = $serviceName;
        $item['name'] = $serviceName;
        $item['PID'] = $process['PID'];
        $item['listening_ports'] = $process['listening_ports'] ?? '—';

        if (isset($this->bindAddress[$topic])) {
            $item['mme_add'] = $this->bindAddress[$topic];
        } else {
            foreach ($process['config'] ?? [] as $configKey => $configValue) {
                $this->extractProcessConfig($item, $configKey, $configValue);
            }
        }

        return $item;
    }
    private function extractProcessConfig(&$item, $configKey, $configValue)
    {
        if (strpos($configKey, '.metrics') !== false) {
            $metrics = $configValue[0];
            $item['metrics_addr'] = $metrics['addr'];
            $item['metrics_port'] = $metrics['port'];
        } elseif (strpos($configKey, 's1ap.server') !== false ||
            strpos($configKey, 'sbi.server') !== false ||
            strpos($configKey, 'gtpu.server') !== false ||
            strpos($configKey, 'ngap.server') !== false) {
            $mme = $configValue[0];
            $item['mme_add'] = $mme['address'];
        } elseif (strpos($configKey, 'tai') !== false) {
            $tac = $configValue[0];
            $item['tac'] = $tac['tac'];
        } elseif (strpos($configKey, 'nsi') !== false) {
            $nsi = $configValue[0];
            $item['sst'] = $nsi['s_nssai']['sst'];
        }
    }

    public function startedServicesAction($network = null): array
    {
        if ($network === null) {
            $settings = (new General())->getNodes();
            $enabled = array_filter(
                ['enablefour', 'enablefiveSA', 'enablefiveNSA', 'enableupf'],
                static fn ($mode) => (string)($settings[$mode] ?? '') === '1'
            );
            $network = count($enabled) === 1 ? reset($enabled) : null;
        }
        $result = $network === null ? [] : $this->getProcessNamesAction($network);
        $this->request = new Request();
        $itemsPerPage = $this->request->getPost('rowCount', 'int', 9999);
        $currentPage = $this->request->getPost('current', 'int', 1);
        $offset = ($currentPage - 1) * $itemsPerPage;
        $searchPhrase = $this->request->getPost('searchPhrase', 'string', '');

        $filteredResult = $this->filterResults($result, $searchPhrase);
        $sort = $this->request->getPost('sort', null, []);
        $filteredResult = self::sortResults($filteredResult, is_array($sort) ? $sort : []);
        $paginatedResult = array_slice($filteredResult, $offset, $itemsPerPage);
//        return $filteredResult;
        return [
            'total' => count($filteredResult),
            'rowCount' => $itemsPerPage,
            'current' => $currentPage,
            'rows' => $paginatedResult,
        ];
    }

    private static function sortResults(array $rows, array $sort): array
    {
        $allowed = ['name', 'PID', 'mme_add', 'listening_ports'];
        $sort = array_intersect_key($sort, array_flip($allowed)) ?: ['name' => 'asc'];
        usort($rows, static function ($a, $b) use ($sort) {
            foreach ($sort as $field => $direction) {
                $left = (string)($a[$field] ?? '');
                $right = (string)($b[$field] ?? '');
                // Missing listeners and stopped processes always follow active values.
                $missingLeft = in_array($left, ['', '—', 'Stopped', 'Unavailable'], true);
                $missingRight = in_array($right, ['', '—', 'Stopped', 'Unavailable'], true);
                if ($missingLeft !== $missingRight) {
                    return $missingLeft ? 1 : -1;
                }
                if ($field === 'PID' && ctype_digit($left) && ctype_digit($right)) {
                    $comparison = (int)$left <=> (int)$right;
                } elseif ($field === 'mme_add' && @inet_pton($left) !== false && @inet_pton($right) !== false) {
                    $comparison = strcmp(inet_pton($left), inet_pton($right));
                } else {
                    $comparison = strnatcasecmp($left, $right);
                }
                if ($comparison !== 0) {
                    return strtolower((string)$direction) === 'desc' ? -$comparison : $comparison;
                }
            }
            return strnatcasecmp((string)($a['name'] ?? ''), (string)($b['name'] ?? ''));
        });
        return $rows;
    }

    private function filterResults(array $results, string $searchPhrase): array
    {
        if ($searchPhrase === '') {
            return $results;
        }

        return array_filter($results, function ($item) use ($searchPhrase) {
            foreach ($item as $value) {
                if (strpos($value, $searchPhrase) !== false) {
                    return true;
                }
            }
            return false;
        });
    }

    /**
     * @throws ReflectionException
     */
    public function getStartedServicesAction($uuid = null): array
    {
        return $this->getBase("configs", "configs.config", $uuid);
    }

    /**
     * @throws ReflectionException
     * @throws UserException
     */
    public function setStartedServicesAction($uuid): array
    {
        return $this->setBase("configs", "configs.config", $uuid);
    }
}
