---
name: logisim-circuit
description: Use when a task needs a Logisim Evolution (.circ) circuit built, edited, checked, or verified from a netlist or an experiment-lab requirement — placing components without overlap, routing wires orthogonally, catching width mismatches / accidental shorts / dangling or disconnected nets, proving the circuit with Logisim test vectors, and exporting PNG screenshots. Supports the common Memory/Arithmetic/Plexers/Wiring components of Logisim Evolution 5.0.0, plus subcircuit black boxes with custom colored appearances.
---

# Building Logisim circuits

Logisim `.circ` files are XML with **absolute grid coordinates**. Hand-writing them works only when every port coordinate, every wire endpoint and every junction is exact; one endpoint resting on another net's wire silently shorts the circuit, and a wrong library index makes the file unopenable. This skill packages a verified geometry table plus a layout/validation/verification pipeline so the circuit is correct before it is ever opened.

## What is verified

Coordinates in `references/geometry.md` were measured against Logisim Evolution **5.0.0** by loading probe projects and reading every component's real end coordinates (`tools/render` includes the Java probe approach). Generated circuits have been run through Logisim test vectors.

| Library | Components |
|---|---|
| Wiring | Pin, Splitter (east/west, spacing/appear), Clock, Constant, **Tunnel**, **Bit Extender** |
| Gates | AND/OR/XOR/NAND/NOR (2/3 input), NOT |
| Plexers | Multiplexer, **Decoder**, **Priority Encoder**, **BitSelector** |
| Arithmetic | Adder, **Subtractor**, **Negator**, **Multiplier**, **Comparator**, **Shifter** |
| Memory | RAM, **ROM**, **Register**, **D Flip-Flop**, **Counter** |
| Base | Text |
| 自定义 | **Subcircuit 黑盒**（同工程子电路，`<comp name="...">` 无 `lib`）+ **自定义外观 `<appear>`**（彩色矩形/文字/`circ-port`） |

## Workflow

1. **Describe the circuit as a netlist** — components with attributes, and nets listing `(component, port)` pairs. Do not think about coordinates yet.
2. **Place** with `lc.place_columns(...)` or explicit `comp.loc = (x, y)`; the placer keeps a minimum gap and guarantees no bounding-box overlap.
3. **Wire / black boxes**: prefer explicit, grid-aligned segments (`c.h(x1, x2, y)` / `c.v(y1, y2, x)`) so the drawing stays readable; `lc.route()` is available for simple fan-outs but is still beta. Use **Tunnel** components with the same `label` instead of long buses.
4. **Validate** with `lc.validate(circuit)` or `lc.validate_report(...)` — it reports overlapping components, width conflicts, dangling ports, collinear overlaps, wire-through-port shorts, splitter/tunnel errors, and true electrical connectivity (all ports of one net must be connected; different nets must not be silently joined).
5. **Emit** with `lc.emit_project([...])`, then **verify** with Logisim test vectors: `python -m lc.verify <circuit> <tv> <file.circ>` (or `lc.run_test_vectors(...)`). It parses Logisim's output because the process exit code is unreliable.
6. **Screenshot** with `python -m lc.render <file.circ> <out-dir>` (headless PNG, using Logisim's own painters).

## Hard rules the validator enforces

- A wire endpoint landing on another net's wire is a **T junction = short**. Crossings where both wires pass through are fine.
- A wire passing through a **component port** (not an endpoint) connects it — usually an accidental short.
- Pin ports are the pin's `loc`; a pin only connects through a wire, never by touching a component edge.
- Splitter branches: `b0` is the **topmost** branch by default; with `facing="west"`, `b0` is the one **closest to `loc`**. `bitK` XML values are 0-based; `none` drops a bit. Default distribution is contiguous blocks, not round-robin.
- A splitter on `loc` is the single side; it works in both directions (split and combine).
- Same-`label` Tunnels are globally connected; widths must match.
- Register/Counter/DFF/RAM/ROM geometry assumes `appearance="logisim_evolution"`.
- Subcircuit instances in the same project have **no `lib` attribute**: `<comp loc="..." name="ChildCircuit"/>`. Their ports come from the child's custom `<appear>`; `<circ-port pin="x,y" dir="in|out">` must point to the child Pin's real `loc` and match its input/output type, and every child Pin must be exposed. Use `lc.box_appearance(child, title=..., fill=...)` for a quick colored block.
- Counter: `ud=1` counts up, `ud=0` counts down; `en=0` stops; `max` must be set explicitly (this library does it for you).
- RAM with `databus="bibus"` has an **OE** port at y+60; only `line=single`, `enables=byte`, `clearpin=false`, synchronous trigger are supported.
- Test-vector binary values must have exactly the column width; decimal values must not have leading zeros.
- Logisim test-vector mode **must not** run with `-Djava.awt.headless=true`; it needs `-Djava.util.prefs.PreferencesFactory=MemPrefsFactory` plus `tools/prefs.jar`.

## Read next

| Task | File |
|---|---|
| Port coordinates, bounds, attribute names, ROM contents format | `references/geometry.md` |
| Build → validate → verify → render loop, test-vector semantics, headless notes | `references/workflow.md` |
| Failure modes that produced real bugs | `references/pitfalls.md` |
| Runnable examples | `examples/demo_decode.py`, `examples/demo_alu.py`, `examples/demo_seq.py`, `examples/demo_ram.py`, `examples/demo_custom_appearance.py` |
| Regression tests | `tests/test_lc.py` |
