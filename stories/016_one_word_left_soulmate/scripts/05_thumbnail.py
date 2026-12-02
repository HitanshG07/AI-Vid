"""Render the opening hook as an unsubtitled thumbnail."""

from importlib import import_module

render = import_module("04_render")
output = render.EP / "output"
output.mkdir(exist_ok=True)
render.render_frames({0: output / "thumbnail.jpg"}, percent=100)
