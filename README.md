# USB dock desk mount

One-piece build123d mount for a **161 × 75 × 27 mm** USB dock with tunable corner tapers on its broad faces. Two desk jaws and the dock cradle are printed together. No snaps, seams, or holes in the desk are required.

![](./assets/cad_demo.png)

## Build and inspect

Requires Docker and Make. The container uses Python 3.12 and build123d 0.11.0. No host Python or CAD software is required to generate the files.

```sh
make image
make test
make export
```

- [`out/mount.stl`](out/mount.stl): the single printable part, already oriented and placed on Z=0.
- [`out/assembly.step`](out/assembly.step): the mount with dock and desk reference bodies. The dock is an envelope without individual ports or feet.
- [`out/preview.svg`](out/preview.svg): a view of the assembly.

## Live 3D viewer

Run `make viewer`, then open [http://127.0.0.1:3939](http://127.0.0.1:3939) in Chrome. Keep one viewer tab open. Saving `mount.py` updates the scene without a page refresh. Use the model tree to hide the desk or dock. Run `make export` to update the print files.

If a rebuild fails, the last working scene stays on screen. Use `docker logs usb-dock-cad-viewer` to inspect the error. Stop the viewer with `make viewer-stop`.

## Layout and print orientation

In use, the dock stands on edge, with its broad face **against the desk edge**. USB ports face up **2 mm below the desktop**. Power and computer ports face down. There is **119 mm clear** between the ends of each port face. The connecting rail is across the room-facing broad face, not between the dock and desk.

The viewer, STEP and STL use print axes: the former XZ plane is now XY, and former +Y is now +Z. The dock length still runs along X. In the exported STL the flat outside face goes on the bed. The footprint is **200 × 93 mm**, before any brim.

The jaws rise from the common backing rather than starting over empty space. On each side, the cap and upper jaw share a flat, uninterrupted top face. The lip is **4 mm thick** and reaches **10 mm** onto the desk. Its exposed top edges have a 1 mm round, and its nose corners have a 2 mm round. Underneath, the lower jaw reaches **14 mm** to leave material around the captive nut. The rail ends flare into the cradle with rounded blends. The jaws have rounded corners, throat fillets and rolled tips; the cradle openings and selected bed edges have lead-in bevels. The horizontal screw bores have 45° roofs. The M4 pockets retain a roughly **4.2 mm bridge** across their flat hex roof. Check those bridges in your slicer; keep support material out of the nut pockets if your printer can bridge them cleanly.

## Fit and hardware

Edit `Dimensions` in `mount.py`:

| Parameter | Default | What to verify |
| --- | ---: | --- |
| `desk_thickness` | 25 mm | Measure at both jaws. Check the edge for bevels, aprons and hardware. |
| `jaw_width`, `upper_reach`, `lower_reach` | 19 mm, 10 mm, 14 mm | Check room beside the dock and on each side of the desk edge. |
| `top_jaw` | 4 mm | Test the thin jaw for flex before use. Increase thickness if needed. |
| `end_cover` | 21 mm | Check the nearest plug housing, port or vent at each end. |
| `side_fit`, `front_fit`, `z_fit` | 0.5 mm, 0.5 mm, 1.5 mm | Allow for print tolerances and protruding feet or seams. |
| `dock_drop` | 2 mm | Check USB plug clearance at the edge. |
| `corner_run`, `corner_fullness` | 13 mm, 0.80 | Set where the taper starts and how far the dock reaches into the corner. |
| `corner_relief` | 0.08 | Extra fullness in the pocket only, to leave room for a squarer-than-modeled dock. |
| `dock_fasteners` | Off | Enable only if the dock moves too much in the cradle. |

The dock profile uses one cubic Bézier per corner. Increase `corner_fullness` to keep more material near the corner; decrease it for a more cut-back corner. Set `corner_run=10` and `corner_fullness=0.5523` to approximate the previous R10. These parameters do not change the outside round of the mount.

Use **two M4 plain hex nuts** (7 mm across flats, 3.2 mm thick) and two M4 desk screws with non-marring pads around 8 mm in diameter. The screw axes sit 6 mm in from the edge, so check that the pads land flat, especially on a beveled desktop. Try 22–25 mm screws, then check pad thickness and thread engagement. Protect the top of the desk as needed.

1. Load the nuts from the open side of each jaw and start the screws from below. Leave the tips clear.
2. Place the unplugged dock in the cradle through its open broad side. Slide the dock and mount onto the desk edge together. The desk edge closes the open side of the cradle.
3. Hand-tighten the desk screws. Check that plugging and unplugging cables does not shift the mount or lift the dock out of the cradle.

For optional dock fasteners, set `dock_fasteners=True` and increase `end_cover` to 24 mm to leave material around the nuts with the 13 mm taper. This puts two M4 soft-tip screws **128 mm apart** and leaves 113 mm clear on the port faces. Check for solid contact spots on the downward-facing port face and fit the screws before placing the dock in the cradle.

The CAD checks do not establish print strength. Check slicer layers, fit and clamping loads with a prototype before relying on it to hold the dock.
