"""Local Ubuntu VM for the Terraform lab. Run through Terraform."""
import io
import os
from pathlib import Path
import subprocess as sp
import sys
import time

name = "study-lab"
base = Path(os.environ.get("STUDY_HOME", Path.home() / ".study-lab")).resolve()
base.mkdir(exist_ok=True)
key = base / "study_ed25519"
vbox = Path(os.environ["ProgramFiles"]) / "Oracle/VirtualBox/VBoxManage.exe"


def run(*args):
    sp.run(list(map(str, args)), check=True)


def create():
    import pycdlib
    image = base / "noble.vmdk"
    if not image.exists():
        raise SystemExit("Download Ubuntu Noble amd64 cloud VMDK first")
    if not key.exists():
        run("ssh-keygen", "-t", "ed25519", "-N", "", "-f", key)
    pub = key.with_suffix(".pub").read_text().strip()
    iso = pycdlib.PyCdlib()
    iso.new(interchange_level=3, vol_ident="CIDATA", rock_ridge="1.09", joliet=3)
    for filename, data in {
        "meta-data": "instance-id: study-lab\nlocal-hostname: study-lab\n",
        "user-data": f"#cloud-config\nssh_authorized_keys:\n  - {pub}\nssh_pwauth: false\n",
    }.items():
        raw = data.encode()
        iso.add_fp(io.BytesIO(raw), len(raw), "/" + filename.upper().replace("-", "_") + ".;1",
                   rr_name=filename, joliet_path="/" + filename)
    seed = base / "seed.iso"
    iso.write(str(seed))
    iso.close()
    disk = base / name / "ubuntu.vdi"
    run(vbox, "createvm", "--name", name, "--ostype", "Ubuntu_64", "--basefolder", base, "--register")
    run(vbox, "clonemedium", "disk", image, disk, "--format", "VDI")
    run(vbox, "modifymedium", "disk", disk, "--resize", 20480)
    run(vbox, "modifyvm", name, "--memory", 1536, "--cpus", 2, "--ioapic", "on",
        "--nic1", "nat", "--natpf1", "ssh,tcp,127.0.0.1,22242,,22",
        "--natpf1", "web,tcp,127.0.0.1,18080,,80",
        "--natpf1", "dokku,tcp,127.0.0.1,18082,,18082")
    run(vbox, "storagectl", name, "--name", "SATA", "--add", "sata")
    for port, kind, medium in [(0, "hdd", disk), (1, "dvddrive", seed)]:
        run(vbox, "storageattach", name, "--storagectl", "SATA", "--port", port,
            "--device", 0, "--type", kind, "--medium", medium)
    run(vbox, "startvm", name, "--type", "headless")


def provision():
    opts = ["-i", str(key), "-o", "BatchMode=yes", "-o", "ConnectTimeout=5",
            "-o", "StrictHostKeyChecking=accept-new", "-o", f"UserKnownHostsFile={base / 'hosts'}"]
    host = "ubuntu@127.0.0.1"
    ssh = ["ssh", "-p", "22242", *opts, host]
    for _ in range(60):
        if sp.call([*ssh, "true"]) == 0:
            break
        time.sleep(5)
    else:
        raise SystemExit("SSH did not become ready")
    run(*ssh, "cloud-init status --wait")
    run("scp", "-P", "22242", *opts, "nginx.yml", "index.html", "../dokku.sh", host + ":")
    run(*ssh, "command -v ansible-playbook || (sudo apt-get update && sudo apt-get install -y --no-install-recommends ansible-core)")
    run(*ssh, "ansible-playbook nginx.yml")


if sys.argv[1] == "create":
    create()
elif sys.argv[1] == "web":
    provision()
elif sys.argv[1] == "stop":
    run(vbox, "controlvm", name, "acpipowerbutton")
