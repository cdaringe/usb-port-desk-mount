"""Push a new assembly to OCP Viewer when mount.py changes."""

from pathlib import Path
from runpy import run_path
from threading import Thread
from time import sleep
from traceback import print_exc

from ocp_viewer import Camera, set_port, show
from ocp_viewer.server import Viewer, create_server

PORT = 3939
SOURCE = Path(__file__).with_name("mount.py")
NAMES = ("One-piece mount", "Dock (reference)", "Desk (reference)")
COLORS = ("#4682b4", "#696969", "#deb887")


def publish(shapes: tuple, reset_camera: bool) -> None:
    show(
        *shapes,
        names=list(NAMES),
        colors=list(COLORS),
        alphas=[1, 0.75, 0.45],
        up="Z",
        reset_camera=Camera.RESET if reset_camera else Camera.KEEP,
    )
    print("Sent assembly to viewer.")


def watch(viewer: Viewer, server_thread: Thread) -> None:
    stamp, shapes = None, None
    shown_browser, shown_shapes = None, None
    while server_thread.is_alive():
        try:
            modified = SOURCE.stat().st_mtime_ns
            if modified != stamp:
                stamp = modified
                model = run_path(str(SOURCE))
                shapes = (model["build"](), *model["references"](model["DEFAULT"]))
        except Exception:
            print("Model rebuild failed; keeping the last valid assembly.")
            print_exc()

        browser = viewer.browser
        changed = browser is not shown_browser or shapes is not shown_shapes
        if browser is not None and shapes is not None and changed:
            try:
                publish(shapes, reset_camera=browser is not shown_browser)
            except Exception:
                print_exc()
            shown_browser, shown_shapes = browser, shapes
        sleep(0.35)


def main() -> None:
    viewer, server = create_server({"host": "0.0.0.0", "port": PORT})
    thread = Thread(target=server.serve_forever, daemon=True)
    set_port(PORT)
    thread.start()
    print(f"Open http://127.0.0.1:{PORT} in Chrome. Watching {SOURCE.name}.")
    try:
        watch(viewer, thread)
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
        if viewer.browser is not None:
            viewer.browser.close()
        thread.join()


if __name__ == "__main__":
    main()
