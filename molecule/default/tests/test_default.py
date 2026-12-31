import os

import testinfra.utils.ansible_runner

testinfra_hosts = testinfra.utils.ansible_runner.AnsibleRunner(
    os.environ['MOLECULE_INVENTORY_FILE']).get_hosts('all')


def test_hosts_file(host):
    f = host.file('/etc/hosts')

    assert f.exists
    assert f.user == 'root'
    assert f.group == 'root'


def test_acme_sh_installed(host):
    f = host.file('/opt/letsencrypt/acme.sh')

    assert f.exists
    assert f.is_executable


def test_acme_sh_global_wrapper(host):
    f = host.file('/usr/local/bin/acme.sh')

    assert f.exists
    assert f.is_executable


def test_acme_account_conf(host):
    f = host.file('/opt/letsencrypt/account.conf')

    assert f.exists
