# MarketAtlas Architecture Assessment

## Original assessment

This design review predates the current release. See [deployment](DEPLOYMENT.md) for the active service contracts.

```mermaid
flowchart LR
  UI[Globe and panels] --> WorldStore[WorldStore]
  UI --> IntelBus[IntelligenceBus]
  Text[Atlas text brain] --> CommandBus[AtlasCommandBus]
  CommandBus --> Handler[AtlasCommandHandler]
  Handler --> FocusBus[Globe focus bus]
  Handler --> VizBus[Visualization bus]
  Handler --> Router[Route navigation]
  Globe[CinematicGlobe] --> WorldStore
  Globe --> IntelBus
  WS[World WebSocket] --> WorldStore
  GraphWS[Graph WebSocket] --> WorldStore
  API[Backend API] --> WS
  API --> Prediction[Prediction and geopolitical services]
```

## Findings

- The globe is already the primary surface and has reusable camera, polygon, route, company, and causal-graph rendering in `frontend/src/features/globe/CinematicGlobe.tsx`.
- Atlas control is split across `commandBus`, `globeFocusBus`, `visualizationBus`, `intelligenceBus`, React Router, and `WorldStore`. Commands can mutate one surface without producing a complete, inspectable application state.
- `AtlasCommandHandler` is the best existing action boundary. It should become the single executor for text and direct-manipulation intents.
- `useLiveWorldSocket` uses one parser for unrelated world and graph protocols and does not send the backend subscription handshake.
- `WorldStore` seeds market intelligence and periodically creates synthetic events. `predictionApi.ts` generates random financial conclusions when the backend fails. These paths must be explicit demo data only and must never be presented as live intelligence.
- Backend prediction, event, graph, and market services already provide reusable intelligence contracts. The frontend should preserve their provenance, freshness, uncertainty, and degraded states instead of replacing them with local fallback conclusions.
- The health endpoint reports broad service status but does not expose feature capabilities to the UI.
- The frontend build currently depends on `topojson-client` and `world-atlas` assets; the environment must install frontend dependencies before build validation can be trusted.

## Target control model

```mermaid
flowchart LR
  Input[Click or text] --> Intent[Atlas intent]
  Intent --> Tools[Typed Atlas tools]
  Tools --> State[Canonical Atlas application state]
  State --> Globe[Globe camera, layers, highlights]
  State --> Panels[Market, graph, evidence panels]
  State --> Response[Typed response and sources]
  Evidence[Market, news, geopolitical feeds] --> State
```

The canonical state is the shared context for Atlas. Tools are deterministic UI actions; analysis services remain responsible for evidence-backed conclusions. A failed service returns `unavailable`, `stale`, or `degraded`, never fabricated financial output.

### Current implementation boundary

The existing `GET /api/v1/live-events/observation` route is the read-only
evidence boundary. It returns the typed `EvidenceObservation` contract and
composes persisted live events, source articles, impacts, affected assets,
market quotes, and causal links. Atlas tools consume this route through
`executeAtlasToolAsync`; deterministic globe commands still execute through
`AtlasCommandHandler`.

World WebSockets use the backend channel subscription protocol at `/ws`.
Graph WebSockets use the graph-engine command protocol at `/ws/graph`; the
frontend parses their `{type, data, timestamp}` envelopes separately.

## Phased implementation

1. Establish canonical Atlas state and typed action execution; validate WebSocket contracts; remove deceptive fallbacks.
2. Expand globe layers and camera/highlight commands through the canonical action boundary.
3. Route typed requests through the same tool plan and expose current UI context to the agent.
4. Project event-to-market causal chains with provenance and uncertainty onto the globe.
5. Add professional market surfaces around the globe without displacing it as the primary interface.
6. Harden accessibility, performance, observability, and contract coverage.
