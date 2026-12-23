"""Monitor only an exact, explicitly selected episodes 2–4 invocation."""
import importlib.util
import sys
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r11"))
spec=importlib.util.spec_from_file_location("third_guard",HERE.parent/"r11/manage.py")
prior=importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
guard=prior.guard
PINS={
    "../r11/manage.py":"5d1a2b5d93f408354c04075fc9a63e839ebc2e2aa4b221ca6b58e5666612f771",
    "episodes.py":"0ec9e122b42a10aef097c9ab7f35433267c51934f25f70dc08287e75c1a9bc55",
    "resume_safe.py":"cd7bfdfc87af6c7e036023f10a8e0386989179556e305e77b4ab394899d73152",
    "templates.json":"26986927eb0237cd2692a6b7f4bd6962cf5d60f50dbea7e6bb4ebb45c18259b0",
    "publisher/deliver.py":"274b02ceec6ce549093de728f10bf3225f9598843ae88541e38c5c177b50c079",
    "../../../encode/gpu/render-r06.py":"d0784ecd72f2a4b40eaed5d0a0b2860ea52d5bd44cd0f0c9f9caa935c54ea70e",
}


def install(pid,born,normal,repairs):
    guard.need(normal and repairs==["common-024","common-026"],"Wrong episode arguments")
    prior.install(pid,born,normal,repairs)
    guard.PINNED.update({(HERE/name).resolve():digest for name,digest in PINS.items()})
    guard.TARGET=HERE/"resume_safe.py"
    guard.COMMAND[4]=str(guard.TARGET)
    guard.INITIAL=guard.COMMAND.copy()


if __name__=="__main__":
    prior.prior.prior.prior.prior.prior.main(install)
