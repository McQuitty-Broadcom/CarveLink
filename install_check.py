"""Windows lifecycle check with real exe payloads in a disposable profile.

python install_check.py dist/0.8.1/CarveLink.exe [dist/0.8.0/CarveLink.exe]
"""
import asyncio
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import bridge
import installer


async def verify(exe):
    params = StdioServerParameters(command=str(exe),args=["--stdio"],env=dict(os.environ))
    async with stdio_client(params) as io, ClientSession(*io) as session:
        await session.initialize()
        res = await session.call_tool("diagnostics",{})
        assert not res.isError, res.content
        diag = json.loads(res.content[0].text)
        assert diag["matching_gadget"] and diag["codex_config"] and diag["installed_version"]==diag["version"],diag
        print("Verified installed",diag["version"])


def check(current,previous):
    with TemporaryDirectory() as tmp, patch.dict(os.environ,USERPROFILE=tmp,LOCALAPPDATA=tmp,
             PUBLIC=str(Path(tmp)/"Public"),PROGRAMDATA=tmp), patch("tkinter.messagebox.askyesno",return_value=True), \
             patch("tkinter.messagebox.showinfo"):
        root = Path(tmp)
        gadget = bridge.gadget_location()
        if Path.home()!=root or not gadget.is_relative_to(root):
            raise RuntimeError("Profile isolation failed")
        home = root/"CarveLink"
        config = root/".codex/config.toml"
        config.parent.mkdir()
        original = b"# Preserve unrelated settings\n"
        config.write_bytes(original)
        projects = root/"Documents/CarveLink Projects"
        projects.mkdir(parents=True)
        marker = projects/"keep.txt"
        marker.write_bytes(original)
        exe = home/"CarveLink.exe"

        def setup(file,*args):
            with patch.object(sys,"executable",str(file)), patch.object(sys,"argv",[str(file),*args]):
                installer.setup(home)

        setup(previous)
        assert exe.read_bytes()==previous.read_bytes()
        setup(current)
        assert exe.read_bytes()==current.read_bytes()
        asyncio.run(verify(exe))
        setup(current,"--rollback")
        assert exe.read_bytes()==previous.read_bytes()
        setup(current,"--uninstall")
        assert config.read_bytes()==marker.read_bytes()==original
        assert not gadget.exists() and not exe.exists()
        assert all(not (home/f).exists() for f in ("client.json","codex.toml","CarveLink.vgadget"))
        print("Install, upgrade, rollback, uninstall and preservation passed")


if __name__=="__main__":
    files = [Path(arg).resolve(strict=True) for arg in sys.argv[1:]]
    check(files[0],files[-1])
