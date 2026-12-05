<?php
namespace OPNsense\Base {
    class ApiMutableModelControllerBase { public function throwReadOnly() {} }
}
namespace OPNsense\Mvc {
    class Request {
        public static array $values=[];
        public function isPost() { return true; }
        public function getPost($name,$filter=null,$default=null) { return self::$values[$name] ?? $default; }
    }
}
namespace OPNsense\Core {
    class Config {
        public static function getInstance() { return new self(); }
        public function lock() {} public function save() {}
    }
    class Backend {
        public static array $calls=[];
        public function configdpRun($command,$args) {
            self::$calls[]=$command;
            return '{"result":"saved","changed":true,"transaction":"service-example"}';
        }
        public function configdRun($command) {
            self::$calls[]=$command;
            return str_ends_with($command,' status') ? 'epcmmed is running as pid 123.' : 'OK';
        }
    }
}
namespace OPNsense\OPNCell {
    class General {
        public string $daemon_logging='';
        public static string $saved='';
        public function serializeToConfig() {self::$saved=$this->daemon_logging;}
    }
}
namespace {
    require __DIR__.'/../../opncell/src/opnsense/mvc/app/models/OPNsense/OPNCell/ServiceNames.php';
    require __DIR__.'/../../opncell/src/opnsense/mvc/app/controllers/OPNsense/OPNCell/Api/GeneralController.php';
    $controller=new \OPNsense\OPNCell\Api\GeneralController();
    $controller->request=new \OPNsense\Mvc\Request();
    \OPNsense\Mvc\Request::$values=['debug_logging'=>'0','restart'=>'0','state'=>str_repeat('a',64)];
    $result=$controller->editServerConfigAction('open5gs-mmed,123,127.0.0.2');
    if ($result['result']!=='saved' || !$result['restart_required']) throw new \RuntimeException('Deferred save failed');
    if (\OPNsense\Core\Backend::$calls!==['opncell editServerConf']) throw new \RuntimeException('Deferred save restarted a daemon');
    if (json_decode(\OPNsense\OPNCell\General::$saved,true)!==['mme'=>'info']) throw new \RuntimeException('Level not persisted');
    \OPNsense\Core\Backend::$calls=[];
    \OPNsense\Mvc\Request::$values['restart']='1';
    \OPNsense\Mvc\Request::$values['debug_logging']='1';
    $result=$controller->editServerConfigAction('open5gs-mmed,123,127.0.0.2');
    if ($result['restart_required'] || \OPNsense\Core\Backend::$calls!==['opncell editServerConf','mmed restart','mmed status']) throw new \RuntimeException('Opt-in restart failed');
    echo "PASS: deferred save does not restart; opt-in restart affects only selected daemon; logging selection persists\n";
}
