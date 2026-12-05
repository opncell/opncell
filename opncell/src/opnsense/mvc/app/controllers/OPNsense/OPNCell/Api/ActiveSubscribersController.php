<?php
namespace OPNsense\OPNCell\Api;

use OPNsense\Base\ApiControllerBase;
use OPNsense\Core\Backend;

class ActiveSubscribersController extends ApiControllerBase
{
    public function searchAction(): array
    {
        if (!$this->request->isPost()) {
            $this->response->setStatusCode(405,'Method Not Allowed');
            return [];
        }
        $data=json_decode((string)(new Backend())->configdRun('opncell activeSubscribers'),true);
        $current=max(1,(int)$this->request->getPost('current','int',1));
        $limit=max(1,min(100,(int)$this->request->getPost('rowCount','int',25)));
        $empty=['rows'=>[],'current'=>$current,'rowCount'=>$limit,'total'=>0,'status'=>'unavailable'];
        if (!is_array($data) || ($data['status'] ?? '') !== 'ok') {
            return $empty+['message'=>$data['message'] ?? gettext('Live subscriber state unavailable')];
        }
        $rows=$data['rows'];
        $filter=$this->request->getPost('registration',null,'registered');
        if ($filter==='registered') $rows=array_filter($rows,static fn($row)=>$row['registration']==='registered');
        $search=substr(trim((string)$this->request->getPost('searchPhrase','string','')),0,128);
        if ($search!=='') $rows=array_filter($rows,static fn($row)=>stripos(implode(' ',array_values($row)),$search)!==false);
        $sort=$this->request->getPost('sort',null,[]);
        $allowed=['imsi','registration','connection','radio','sessions','networks','source'];
        $sort=is_array($sort) ? array_intersect_key($sort,array_flip($allowed)) : [];
        if (!$sort) $sort=['imsi'=>'asc'];
        usort($rows,static function($a,$b) use($sort) {
            foreach($sort as $key=>$direction) {
                $cmp=in_array($key,['radio','sessions']) ? strnatcmp((string)$a[$key],(string)$b[$key]) : strcmp((string)$a[$key],(string)$b[$key]);
                if ($cmp) return $direction==='desc' ? -$cmp : $cmp;
            }
            return strcmp($a['imsi'],$b['imsi']);
        });
        return ['status'=>'ok','rows'=>array_slice($rows,($current-1)*$limit,$limit),'total'=>count($rows),'current'=>$current,'rowCount'=>$limit,
                'source'=>$data['source'],'observed_at'=>$data['observed_at'],'registered'=>$data['registered'],'connected'=>$data['connected']];
    }
}
