sa-acme-sh
==========

[![CI](https://github.com/softasap/sa-acme-sh/actions/workflows/ci.yml/badge.svg)](https://github.com/softasap/sa-acme-sh/actions/workflows/ci.yml)

Helper role to provision the [acme.sh](https://github.com/acmesh-official/acme.sh)
ACME client (successor in spirit of the original Let's Encrypt `le.sh`) and
issue/renew Let's Encrypt (or ZeroSSL/Google/Actalis) certificates for your
nginx/apache/haproxy sites.

What the role does
------------------

- creates a dedicated system user `le` with its home at the acme.sh working
  directory (default `/opt/letsencrypt`)
- clones the upstream repo at a pinned release (default `3.1.8`, upstream
  moved from `Neilpang/acme.sh` to `acmesh-official/acme.sh`) and runs
  `acme.sh --install`, which copies the binary, writes the environment
  config (`acme.conf`: `LE_WORKING_DIR`, `LE_CONFIG_HOME`, `CERT_HOME`) and
  registers the renewal cron job **for the `le` user** (the current-version
  renewal mechanic — the entry runs `acme.sh --cron --home ...` 4 times a
  day at randomized hours)
- optionally registers your ACME account (`le_account_email`) with the
  selected CA (`le_ca`: shorthand `letsencrypt`, `letsencrypt_test`,
  `zerossl`, `google`, `googletest`, `sslcom`, `actalis` or a full
  directory URL)
- installs a global wrapper `/usr/local/bin/acme.sh` that sources the
  environment config, so interactive use works out of the box
- creates the `.well-known/acme-challenge` webroot directory
- installs passwordless sudoers reload/restart overrides for
  apache/nginx/haproxy (mode `0440`), so `reloadcmd` hooks can restart your
  webserver as the `le` user
- issues certificates for `le_domains` on first converge and installs them
  (`--install-cert`) with optional `reloadcmd`
- supports the upgrade path (`acmesh_upgrade: true` → `acme.sh --upgrade`)

Example of usage:

Simple

```YAML

     - {
         role: "sa-acme-sh",
         option_setup_cron: true
       }


```

Advanced

```YAML

vars:

  my_le_config_properties: 
    - {regexp: "^export GD_Key=*", line: "export GD_Key=OHOH"}
    - {regexp: "^export GD_Secret=*", line: "export GD_Secret=AHAH"} 

  roles:
    - {
        role: "sa-acme-sh",

        option_setup_cron: true,

        le_wellknown_path: "/var/www/.well-known/acme-challenge",
        acmesh_version: "3.1.8",
        le_account_email: "you@example.com",
        le_ca: "letsencrypt",
        le_config_properties: "{{ my_le_config_properties }}" 
      }


```

## Issuing certificate example:

The role issues certificates for every entry of `le_domains` during converge
(`option_run_once: true`). Re-running converge on an unchanged, unexpired
certificate is a no-op (acme.sh skips with "Next renewal time is ..."); the
daily cron job handles renewals.

```YAML

  le_domains:
    - names: "voronenko.net www.voronenko.net"
      dns: "dns_gd"                      # DNS-01 via a DNS provider API
      pre_params: ""                     # flags before --issue
      post_params: ""                    # flags after --issue
      ssl_install_path: "/etc/nginx/ssl"
      certname: "voronenko_net"          # optional base name of installed files
      reloadcmd: "sudo /usr/sbin/service nginx reload"

```

### Certificate issuing via godaddy provider

```sh

export GD_Key=***
export GD_Secret=***
acme.sh --issue -d voronenko.net -d www.voronenko.net --dns dns_gd

```

Listing certificates
```
acme.sh --list
Main_Domain    KeyLength  SAN_Domains        Created                       Renew
voronenko.net  ""         www.voronenko.net  Wed Mar  6 12:37:30 UTC 2019  Sun May  5 12:37:30 UTC 2019
```

### Certificate issuing using .wellknown

nginx.conf
```
location /.well-known/acme-challenge/ {
  default_type "text/plain";
  root /var/www/;
}
```

```sh
acme.sh -d voronenko.net -d www.voronenko.net --webroot /var/www/ --issue
```

## Role variables

| variable | default | meaning |
|---|---|---|
| `acmesh_repo` | `https://github.com/acmesh-official/acme.sh.git` | upstream repo (moved from `Neilpang/acme.sh`) |
| `acmesh_version` | `3.1.8` | pinned upstream release; legacy default `2.8.3` cloned from the dead `Neilpang` archive URL |
| `acmesh_upgrade` | `false` | run `acme.sh --upgrade` (latest upstream release) during converge |
| `le_base_install_dir` | `/opt` | install root; clone lands in `<base>/acme.sh` |
| `le_install_dir` | `/opt/letsencrypt` | acme.sh working dir + `le` user home |
| `le_config_dir` | `/opt/letsencrypt` | `LE_CONFIG_HOME` (account.conf, CA state) |
| `le_wellknown_path` | `/var/www/.well-known/acme-challenge` | webroot challenge dir |
| `le_account_email` | `""` | when set, the ACME account is registered with the CA |
| `le_ca` | `letsencrypt` | `--server` shorthand or directory URL; `""` restores the acme.sh built-in default (ZeroSSL) |
| `le_config_properties` | `[]` | extra `lineinfile` edits in `acme.conf` (e.g. DNS API keys) |
| `le_overrides` | `[apache, nginx, haproxy]` | sudoers reload overrides installed for these services |
| `option_setup_cron` | `true` | let `acme.sh --install` register the renewal cron job |
| `option_run_once` | `true` | issue certificates for `le_domains` during converge |
| `le_domains` | `[]` | certificate list (see example above) |

Notes:

- acme.sh ≥ 3.1.8 defaults to `ec-384` keys and ZeroSSL as the default CA
  (since 2021). ZeroSSL registration requires an account email, so the role
  pins `le_ca: letsencrypt` to keep the out-of-box path working; set
  `le_ca: ""` and `le_account_email:` to move to ZeroSSL.
- The renewal cron entry is installed by `acme.sh --install` itself into
  the `le` user's crontab (`acme.sh --cron --home "/opt/letsencrypt"
  --config-home "/opt/letsencrypt"`). The legacy role's hand-rolled 1:00 AM
  entry pointing at the wrapper is gone — acme.sh manages (and refreshes)
  its own entry, which is the current-version renewal mechanic.
- `CERT_HOME` (`/opt/letsencrypt/certs`) is persisted into `account.conf`
  during install, so the cron-driven renewal scans the same cert store as
  interactive/ansible-issued runs.

Usage with ansible galaxy workflow
----------------------------------

If you installed the `sa-acme-sh` role using the command


`
   ansible-galaxy install softasap.sa-acme-sh
`

the role will be available in the folder `library/softasap.sa-acme-sh`
Please adjust the path accordingly.

```YAML

     - {
         role: "softasap.sa-acme-sh"
       }

```

Development / testing
---------------------

Molecule scenarios (local Poetry env: `poetry install`, then
`make molecule-libvirt` / `make molecule-docker`):

- `default` — libvirt VM matrix: ubuntu2404, debian13, rocky9, alpine319.
- `docker` — ubuntu2404 + ubuntu2604 containers (CI suite; GH runners have
  no KVM).

The test converge registers a REAL ACME account with the VM/container
against the Let's Encrypt **staging** endpoint (`letsencrypt_test`), and the
verifier re-validates it live — a genuine CA round trip that needs nothing
but outbound HTTPS. Full certificate issuance is not exercised in the lab:
staging challenges require a publicly resolvable domain, which lab VMs
(without public DNS) cannot provide.

The `travis-ci.com` CI of the legacy repo is discontinued; CI moved to
GitHub Actions (`.github/workflows/ci.yml`).

Dropped legacy knobs: `option_leave_prolongation_endpoint` (declared in the
legacy defaults, never referenced by any task).

## Migration notes

### From 0.3.0

- `option_leave_prolongation_endpoint` — removed. Never read by any task, so setting it had no effect; there is nothing to replace.

Copyright and license
---------------------

Code is dual licensed under the [BSD 3 clause] (https://opensource.org/licenses/BSD-3-Clause) and the [MIT License] (http://opensource.org/licenses/MIT). Choose the one that suits you best.

Reach us:

Subscribe for roles updates at [FB] (https://www.facebook.com/SoftAsap/)

Join gitter discussion channel at [Gitter](https://gitter.im/softasap)

Discover other roles at  http://www.softasap.com/roles/registry_generated.html

visit our blog at http://www.softasap.com/blog/archive.html 
