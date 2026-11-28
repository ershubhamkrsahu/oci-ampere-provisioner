# Installation on an Ubuntu Micro host

Do this on a provisioner host you own after reviewing the source. Development of this repository did not access or modify the original deployed Micro server.

From your workstation:

```sh
ssh -i ~/.ssh/oci.key ubuntu@192.0.2.10
```

Replace the documentation address with your host address. Keep the private key on your workstation. On the server, inspect resources:

```sh
free -h
swapon --show
df -h
nproc
cat /etc/os-release
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git curl
```

Obtain the repository from your approved source; no public GitHub destination has been assigned yet. From the checkout:

```sh
python3 -m venv .venv
.venv/bin/pip install --no-cache-dir --require-hashes -r requirements.lock
.venv/bin/pip install --no-cache-dir --no-deps .
cp -n config/config.example.toml config.local.toml
chmod 600 config.local.toml
.venv/bin/oci-provisioner validate
.venv/bin/oci-provisioner plan
```

Runtime direct dependencies are pinned in pyproject.toml; requirements.lock pins and hashes the resolved runtime graph. Keep default dry-run gates until you have selected resources, reviewed IAM and acknowledged possible charges. Never put personal configuration in tracked files.

## Optional swap

A 1 GB host can experience pressure during package installation. Check free storage and existing swap first. If `/swapfile` does not already exist and at least 2 GB plus operating headroom is available, create it:

```sh
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

Do not run mkswap against an existing file without inspecting it. For persistence, inspect `/etc/fstab` and add `/swapfile none swap sw 0 0` exactly once. The installer deliberately does not modify fstab or create swap. Optional swappiness:

```sh
printf '%s\n' 'vm.swappiness=10' | sudo tee /etc/sysctl.d/99-swap.conf
sudo sysctl --system
```

Finish [IAM configuration](iam-configuration.md), [Telegram setup](telegram-setup.md), and [systemd deployment](systemd-deployment.md). Check that no other provisioner is targeting the same resources. Only one installation and state directory may coordinate this request.
