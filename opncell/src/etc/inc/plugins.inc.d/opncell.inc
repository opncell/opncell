<?php

/*
 * Copyright (C) 2025 Digital Solutions
 * Copyright (C) 2025 Wireless Labs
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

use OPNsense\OPNCell\General;

function opncell_devices(): array
{
    // The Assignments page paints named virtual devices green. Only publish
    // epc0 here when its live flags and tunnel owner confirm a running UPF.
    // Otherwise leave the existing platform down/missing indication intact.
    $details = shell_safe('/sbin/ifconfig %s 2>/dev/null', 'epc0');
    if (!preg_match('/^epc0:.*<([^>]+)>/m', $details, $flags) ||
        !preg_match('/Opened by PID ([0-9]+)/', $details, $owner)) {
        return [];
    }
    $flags = explode(',', $flags[1]);
    if (!in_array('UP', $flags, true) || !in_array('RUNNING', $flags, true)) {
        return [];
    }
    $command = trim(shell_safe('/bin/ps -p %s -o comm=', $owner[1]));
    if (basename($command) !== 'open5gs-upfd') {
        return [];
    }
    return [[
        'type' => 'opncell_epc',
        'typedescr' => gettext('UPF TUN interface'),
        'pattern' => '^epc0$',
        'configurable' => true,
        'spoofmac' => false,
        'volatile' => true,
        'names' => ['epc0' => ['descr' => 'epc0']],
    ]];
}

function fourG_enabled(): bool
{
    $model = new General();
    return $model->enablefour->__toString() == "1";
}

function fiveG_enabled(): bool
{
    $model = new General();
    return $model->enablefiveSA->__toString() == "1";
}

function NSA_enabled(): bool
{
    $model = new General();
    return $model->enablefiveNSA->__toString() == "1";
}

function upf_enabled(): bool
{
    $model = new General();
    return $model->enableupf->__toString() == "1";
}

function opncell_services():array
{
    $services = array();

    $commonServiceData = array(
        'configd' => array(
            'restart' => array('%sd restart'),
            'start' => array('%sd start'),
            'stop' => array('%sd stop'),
        ),
        'pidfile' => '/var/run/epc/epc%sd.pid',
    );

    $descriptions = array(
        'mme' => gettext('Mobility Management Entity'),
        'hss' => gettext('Home Subscriber System'),
        'pcrf' => gettext('Policy and Charging Rules Function'),
        'sgwu' => gettext('Serving Gateway User Plane Daemon'),
        'ausf' => gettext('Authentication Server Function'),
        'amf' => gettext('Access and Mobility Function'),
        'udm' => gettext('Unified Data Management'),
        'smf' => gettext('Session Management Function'),
        'pcf' => gettext('Policy and Charging Function'),
        'nssf' => gettext('Network Slice Selection Function'),
        'sgwc' => gettext('Serving Gateway Control Plane'),
        'upf' => gettext('User Plane Function'),
        'nrf' => gettext('Network Repository Function'),
        'scp' => gettext('Service Communication Proxy'),
        'bsf' => gettext('Binding Support Function'),
        'mongo' => gettext('Mongo DB'),
        'udr' => gettext('Unified Data Repository'),

    );

    if (fourG_enabled()) {
        $serviceTypes = array('mme', 'hss', 'pcrf', 'sgwu','sgwc','smf','upf','scp','nrf','mongo');
    } elseif (fiveG_enabled()) {
        $serviceTypes = array('nrf','scp','amf','smf','upf','ausf', 'udm', 'udr', 'pcf',  'nssf', 'bsf','mongo');
    } elseif (NSA_enabled()) {
        $serviceTypes = array('mme', 'hss', 'pcrf', 'sgwu','sgwc','smf','upf','scp','nrf','mongo');
    } elseif (upf_enabled()) {
        $serviceTypes = array('upf','mongo');
    } else {
        return $services;
    }

    foreach ($serviceTypes as $type) {
        $service = array(
            'description' => $descriptions[$type],
            'name' => $type === 'mongo' ? 'mongod' : 'open5gs-' . $type . 'd',
        );

        foreach ($commonServiceData['configd'] as $key => $commands) {
            $service['configd'][$key] = array(sprintf($commands[0], $type));
        }

        // MongoDB can use a custom database directory, so check its process name.
        if ($type !== 'mongo') {
            $service['pidfile'] = sprintf($commonServiceData['pidfile'], $type);
        }

        $services[] = $service;
    }
    return $services;
}
