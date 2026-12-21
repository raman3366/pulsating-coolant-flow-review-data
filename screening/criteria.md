# Title/abstract screening criteria — R024 (version 1, 18 Dec 2026)

Review question: what does time-varying coolant flow (pulsating, pulsed, intermittent, reciprocating or
oscillating flow, or deliberately varied flow rate) do to heat transfer, temperature, uniformity and pumping cost
in **single-phase immersion cooling** of batteries and electronics, and how is it modelled with CFD?

"Unsteady flow" here means the **coolant flow** varies in time (inlet velocity, mass flow rate or direction).
A steady flow with a pulsed **heat load** or pulsed **electric current** is not unsteady flow.

## Decisions (one per record)

| decision | meaning |
|---|---|
| `core` | Primary study (experiment, CFD, analytical or model) of time-varying coolant flow in **single-phase immersion cooling**: the liquid touches the cells or devices directly (dielectric liquid, oil, hydrofluoroether, Novec, fluorinated liquid, ester, mineral/silicone oil, or similar), for batteries, battery modules/packs, electronics, power electronics, servers, CPUs/GPUs. Reports at least one thermal outcome. |
| `fallback` | Primary study of time-varying coolant flow in **indirect liquid** thermal management of batteries or electronics: cold plates, mini/microchannel heat sinks, liquid jackets, tubes, liquid jet impingement on a chip, nanofluid channels for electronics. Reports a thermal outcome. |
| `mechanism` | Primary study of heat transfer under pulsating, oscillating or reciprocating single-phase flow in channels, pipes, ducts, tube banks, cavities, jets or around bodies, **not** tied to a battery/electronics application (any fluid, any year). Includes classic analytical/experimental pulsating-flow heat-transfer papers. |
| `context_review` | Review, survey or perspective article on immersion cooling, battery thermal management, electronics/data-centre liquid cooling, or pulsating/oscillating-flow heat transfer. |
| `context_immersion` | Primary study of **steady** single-phase immersion cooling of batteries or electronics (no flow unsteadiness): useful for §2 and for the CFD-practice critique. |
| `context_other` | Other source useful to the review (CFD verification/uncertainty methods, dielectric fluid properties, battery temperature/ageing effects, pump-energy or PEC metrics). |
| `maybe` | Cannot decide from the title and abstract (often: no abstract and an ambiguous title). |
| `exclude` | None of the above; give one reason code. |

## Exclusion reason codes

- `E1` pulsating/oscillating heat pipe, thermosyphon or loop heat pipe (different mechanism)
- `E2` two-phase only (boiling, condensation, two-phase immersion) with no single-phase unsteady-flow content
- `E3` "pulse/pulsed/oscillating/intermittent" refers to something other than coolant flow (electric current,
  pulse charging/discharging, laser, plasma, pulsed heat load, pulse-width modulation of power, vibration,
  sloshing, thermal cycling, oscillating temperature) and the record is not useful context
- `E4` battery/electronics application cooled by **gas/air only** (put "air" in note); mechanism studies in air go
  to `mechanism` instead
- `E5` off-topic domain (biomedical/blood flow, geophysics, combustion, structures, acoustics, chemistry, etc.)
- `E6` not a research article (editorial, erratum, data/code record, patent, book front matter, table of contents)
- `E7` not in English
- `E8` application study published before 2010 (mechanism papers are exempt)
- `E9` steady-flow study (or other topic) that is not useful context

## Extra fields

- `unsteady_type` for core/fallback/mechanism: `periodic` (sine, square, triangular, on-off with a set period),
  `reciprocating` (flow direction reverses), `scheduled` (flow rate set by a controller or by heat load, not
  periodic), `jet` (pulsed jet), `other`, or empty.
- `app`: `battery`, `power_electronics`, `server_chip` (CPU/GPU/server/data centre/chip/electronics), `channel`
  (generic duct, pipe, heat exchanger), `pv`, `other`.
- `method`: `experiment`, `numerical`, `both`, `analytical`, `review`, `unknown`.
- `basis`: `abstract` or `title_only`.
- `note`: at most 15 words, in your own words; for `core`/`fallback`, name the coolant and the pulsation.

Rules: decide from the record only; do not guess numbers. When a record is plausibly `core` but uncertain, prefer
`maybe` over `exclude`. Preprint and journal versions of the same study are screened separately; say so in note
if you notice.

## Amendment 1.1 (18 Dec 2026)

- Pre-2010 battery/electronics studies of time-varying **liquid** coolant flow (e.g. oscillating-flow liquid cooling of
  processors, reciprocating micro heat spreaders) are the field's seminal work. They are kept as `mechanism` with the
  note "pre-2010 application (seminal)" instead of `E8`. They are not counted in the core/fallback numbers, which
  cover 2010–2026.
- `unsteady_type = scheduled` (flow rate set by a controller, heat load or on/off logic, without a set period) is
  recorded but reported **separately** from periodic/reciprocating/jet pulsation in the scope count. Whether
  controller-scheduled BTMS studies belong in the review's synthesis set is the authors' scope decision.
