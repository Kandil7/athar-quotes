# Code Intelligence

Multi-layered code intelligence powered by codebase-memory-mcp, graphify, and repomix.

## Status

| Layer | Status | Details |
|-------|--------|---------|
| **Structural Graph** | Indexed | `D-AI-Projects-athar-quotes`, 734 nodes, 2969 edges, ready (Python/TOML/YAML) |
| **Multimodal Graph** | Built | 612 nodes, 1348 edges, 49 communities (`graphify-out/graph.json`) |
| **Context Pack** | Ready | Repomix output `d931ad116f6a2c32`, 91 files, 265506 tokens (includes `graphify-out/graph.html`; use ignore patterns for a lean pack) |
| **Watcher** | Not configured | Run `graphify watch .` or re-run `/codebase-memory:init` after changes |

## Architecture

```mermaid
graph TD
    subgraph Interfaces
        CLI[cli.main]
        ECLI[eval_cli.main]
        API[api]
        PRES[presenters]
    end

    subgraph Composition
        BUILD[build_service]
        CFG[Settings]
    end

    subgraph Application
        SVC[QuoteVerificationService]
        EVAL[evaluation / evaluation_cases]
    end

    subgraph Domain
        MODELS[models: Span/Match/Verification/CitationResult]
        DETECT[RegexSpanDetector]
        NORM[ArabicNormalizer / TextNormalizer]
        REFS[refs.parse_claimed_ref]
        GRADES[grades.lookup_grade]
        PORTS[ports: QuoteMatcher/SpanDetector]
    end

    subgraph Infrastructure
        MATCH[IndexedMatcher]
        IDX[InvertedIndex]
        SIM[similarity: char/weighted-word]
        WIN[windows.best_window_score]
        NGRAM[ngram_probe]
        LOAD[loaders: HF/jsonl/graph_eval]
    end

    subgraph EvalTools[tools/eval]
        SHEET[make_labeling_sheet]
        SCORE[score_eval]
        DRAFT[draft_label_jais]
        REFEX[ref_extraction]
    end

    CLI --> BUILD
    ECLI --> BUILD
    API --> BUILD
    BUILD --> SVC
    BUILD --> DETECT
    BUILD --> MATCH
    BUILD --> NORM
    BUILD --> LOAD

    SVC --> DETECT
    SVC --> MATCH
    SVC --> REFS
    SVC --> MODELS
    DETECT --> PORTS
    DETECT --> NORM
    MATCH --> IDX
    MATCH --> SIM
    MATCH --> WIN
    MATCH --> PORTS
    GRADES --> MODELS
    PRES --> MODELS
    LOAD --> MODELS
    NGRAM --> NORM

    SHEET --> REFEX
    SHEET --> SVC
    SCORE --> MODELS
    DRAFT --> SVC
    EVAL --> MODELS

    style MATCH fill:#f99,stroke:#900
    style SVC fill:#f99,stroke:#900
    style DETECT fill:#f99,stroke:#900
    style BUILD fill:#99f,stroke:#009
    style CLI fill:#99f,stroke:#009
    style ECLI fill:#99f,stroke:#009
```

## Quick Reference

| Question | Tool call |
|----------|----------|
| Who calls X? | `codebase-memory-mcp_trace_path(direction="inbound")` |
| What does X call? | `codebase-memory-mcp_trace_path(direction="outbound")` |
| Find by pattern | `codebase-memory-mcp_search_graph(name_pattern="...")` |
| Dead code | `codebase-memory-mcp_search_graph(max_degree=0)` |
| Impact of changes | `codebase-memory-mcp_detect_changes()` |
| Cross-doc references | `graphify_query_graph(query="...")` |
| God nodes | `graphify_god_nodes()` |
| Shortest path | `graphify_shortest_path(from="...", to="...")` |
| Pack for LLM | `repomix_pack_codebase(path="...")` |

## How to re-index

```bash
# Structural graph
codebase-memory-mcp index_repository --project D-AI-Projects-athar-quotes --repo_path D:\AI\Projects\athar-quotes

# Multimodal graph (no LLM)
graphify update . --force
```

## What it covers

- **Structural graph (codebase-memory-mcp):** Python source, tests, scripts, and config symbols (734 nodes, 2969 edges). Entry points include CLI/eval CLIs and eval tool mains. Hotspots: `QuoteVerificationService.verify_citation`, `IndexedMatcher.verify`, `RegexSpanDetector.detect`, `build_service`.
- **Multimodal graph (graphify):** Code + docs cross-references (612 nodes, 1348 edges, 49 communities). Useful for tracing concepts like verification contract, eval workflow, and labeling artifacts across `docs/` and `src/`.
- **Context pack (repomix):** One-shot packed snapshot for LLM onboarding/review. Current pack includes generated `graphify-out/graph.html`; for a lean pack, ignore `graphify-out/`.

## Agent tiers

| Tier | When to use | Tools |
|------|-------------|-------|
| **Scout** | Quick lookup, provisional | 7 graph + 6 repomix tools |
| **Verify** | Task-directed evidence | 15 graph + 10 graphify + coverage checks |
| **Auditor** | Full bounded verification | All tools, complete pagination |

## Notes

- Graph evidence is best-effort. For flagged parse-partial ranges or ignored files, confirm with source reads/grep.
- `graphify-out/` is generated locally by `graphify update`; review before committing.
