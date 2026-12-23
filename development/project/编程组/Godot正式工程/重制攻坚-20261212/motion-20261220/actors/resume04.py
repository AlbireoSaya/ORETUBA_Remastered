"""Do not let a recovered animation service shorten a pending native pose."""
from revision import edit,sub


def actors(s):
    return sub(s,'\tvar source: Texture2D = node.get("texture")\n\tvar entry: Dictionary = _actors.get(index,{})','''\t# The previous request may still be waiting on a static-only page when
\t# the supplemental package becomes available again (menu or quality).
\tvar held: Variant = node.get_node_or_null(Hooks.Pages.HOLD)
\tif held != null:
\t\theld.resume_service = weakref(self)
\t\treturn
\tvar source: Texture2D = node.get("texture")
\tvar entry: Dictionary = _actors.get(index,{})''')


def pages(s):
    s=sub(s,'\tvar stock_paused := false','\tvar stock_paused := false\n\tvar resume_service: WeakRef')
    return sub(s,'\t\t\tif remaining <= 0.0000001:\n\t\t\t\tclear()\n\t\t\treturn','''\t\t\tif remaining <= 0.0000001:
\t\t\t\tvar screen := target
\t\t\t\tvar restore: Variant = resume_service.get_ref() if resume_service else null
\t\t\t\tclear()
\t\t\t\t# Only natural expiry may reattach. Replacement, seek and reset
\t\t\t\t# discard the old delay without publishing any stale callback.
\t\t\t\tif restore != null and is_instance_valid(screen) and screen.is_inside_tree() \\
\t\t\t\t\t\tand screen.has_meta(SOURCE) and not screen.is_queued_for_deletion():
\t\t\t\t\tvar link: Dictionary = screen.get_meta(SOURCE)
\t\t\t\t\tvar host: Node = link.owner.get_ref()
\t\t\t\t\tif host and Motion.service(host,"actors") == restore:
\t\t\t\t\t\trestore.display(screen,link)
\t\t\treturn''')


def adapt():
    edit('motion/actors.gd',actors)
    edit('motion/actors/pages.gd',pages)
