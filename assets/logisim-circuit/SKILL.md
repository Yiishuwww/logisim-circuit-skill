---
name: logisim-circuit
description: Use when a task needs a Logisim Evolution (.circ) circuit built, edited, checked, or verified from a netlist or an experiment-lab requirement — placing components without overlap, routing wires orthogonally, catching width mismatches / accidental shorts / dangling pins, and proving the circuit with Logisim test vectors. Also use when a report needs circuit screenshots from a working project.
---

# Building Logisim circuits

Logisim `.circ` files are XML with **absolute grid coordinates**. Hand-writing them works only when every port coordinate, every wire endpoint and every junction is exact; one endpoint resting on another net's wire silently shorts the circuit, and a wrong library index makes the file unopenable. This skill packages a verified geometry table plus a layout/validation pipeline so the circuit is correct before it is ever opened.

## What is verified

Coordinates in `references/geometry.md` were measured against Logisim Evolution **5.0.0** by simulation probes and confirmed by loading generated files:

| Kind | Verified |
|---|---|
| Pin / Splitter (branch order, branch y, single side) | yes |
| RAM (A / str / clk / Din / Dout) | yes |
| Adder (A / B / S / Cin / Cout), 2:1 and 4:1 MUX, Constant | yes |
| Gates (2-input, 3-input, NOT) | yes |
| Splitters as **combiners** (branches → single) | yes |

## Workflow

1. **Describe the circuit as a netlist** — components with attributes, and nets listing `(component, port)` pairs. Do not think about coordinates yet.
2. **Place** with `lc.place_columns(...)`: components flow left→right in stages; the placer keeps a minimum gap and guarantees no bounding-box overlap.
3. **Wire**: prefer explicit, grid-aligned segments (`("h", x1, x2, y)` / `("v", y1, y2, x)`) so the drawing stays readable; `lc.route()` is available for simple fan-outs but is still beta.
4. **Validate** with `lc.validate(circuit)` — it reports overlapping components, width conflicts, dangling ports, collinear overlaps and endpoint-on-wire shorts.
5. **Emit** with `lc.emit_project([...])`, then **verify** with Logisim test vectors (`references/workflow.md` has the exact commands) before delivering.

## Hard rules the validator enforces

- A wire endpoint landing on another net's wire is a **T junction = short**. Crossings where both wires pass through are fine.
- Pin ports are the pin's `loc`; a pin only connects through a wire, never by touching a component edge.
- Splitter branches: `b0` is the **topmost** branch; `y = loc.y - 10 × fanout` for `b0`.
- A splitter on `loc` is the single side; it works in both directions (split and combine).
- Same-x risers of one net must be merged into a single segment, otherwise the validator flags an overlap.

## Read next

| Task | File |
|---|---|
| Port coordinates, bounds, attribute names | `references/geometry.md` |
| Build → validate → verify loop, test-vector format, headless Logisim | `references/workflow.md` |
| Failure modes that produced real bugs | `references/pitfalls.md` |
| Runnable example | `examples/demo_decode.py` |
