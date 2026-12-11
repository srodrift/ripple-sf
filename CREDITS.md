# Credits

## Reused code
- **Diagrid catalyst-quickstarts, `workflow/python`** (commit `78696d1`): worker
  startup pattern in `main.py` and read-and-clear crash arming in `workflow.py`.
  No LICENSE file at that repository's root. **TODO: confirm reuse terms with the
  organizers.**

## Design references (concepts only; no code or assets copied)
- [Project Safe House](https://github.com/atomic-junky/Project-Safe-House) (MIT): room-grid paths with elevator legs, and camera drag/zoom easing.
- [fallout-shelter-save-editor](https://github.com/kaotickj/fallout-shelter-save-editor): the idea of a floor-by-column room grid and a per-resident location list. We found no license file in the parts we read, so nothing was reused from it.
- All RIPPLE characters, rooms and skyline art are original inline SVG/CSS. No Fallout Shelter or other game assets are included.

## Libraries
| Library | License |
|---|---|
| dapr, dapr-ext-workflow | Apache-2.0 |
| relate-db | Apache-2.0 |
| crewai | MIT |
| opentelemetry-sdk, opentelemetry-exporter-otlp-proto-http | Apache-2.0 |
| fastapi | MIT |
| uvicorn | BSD-3-Clause |
| pyyaml | MIT |
| requests | Apache-2.0 |

## Data sources
Public policy information from SFMTA (sfmta.com), SF.gov and SF Planning; links
in `policies.py` and the README.

## Built today
All other code (simulation, ledger, Relate graph, CrewAI agents, Policy Lab, Health Monitor, UI server and the game frontend) was written at the Durable Agents Hack Day, Dec 11, 2026. Citizens
and Fogline Café are fictional.
