# Architecture

## System Overview

```mermaid
graph TB
    subgraph Research["Research Graph (every 6h)"]
        PR[plan_research] --> DQ[dispatch_queries]
        DQ -->|"Send ×N"| RQ[run_query]
        RQ --> GA[gap_analysis]
        GA -->|"< 10% new"| SV[select_videos]
        GA -->|"gaps remain"| DQ
        SV -->|"Send ×M"| AV[analyze_video]
        AV --> UFL[update_format_library]
        UFL --> SP[score_products]
        SP --> SL[(Shortlist Top 10)]
    end

    subgraph Production["Production Graph (per video)"]
        PP[pick_product] --> FPF[fetch_product_facts]
        FPF --> CF[choose_format]
        CF --> WS[write_scripts ×5]
        WS --> CS[critique_scripts]
        CS -->|"score < 8.0"| WS
        CS -->|"pass"| NG[novelty_guard]
        NG -->|"> 55% similar"| WS
        NG -->|"pass"| CP[compliance_precheck]
        CP --> PS[plan_shots]
        PS --> BS[build_scene]
        BS --> DR[draft_render]
        DR --> VQA[visual_qa]
        VQA -->|"fail"| BS
        VQA -->|"pass"| VA[voice_and_audio]
        VA --> FR[final_render]
        FR --> PM[package_metadata]
        PM --> CG[compliance_gate]
        CG --> HA["⏸ human_approval"]
        HA -->|"approve"| PUB[publish]
        HA -->|"edit"| WS
        HA -->|"reject"| REJ[(rejected + remembered)]
    end

    subgraph Learning["Learning Loop (daily/weekly)"]
        YT[YouTube Metrics] --> RW[compute_reward]
        AC[Associates CSV] --> RW
        RW --> UW[update_weights]
        UW --> CAL[L4 calibration]
        CAL --> RH{reward hacking?}
        RH -->|"yes"| ALERT[alert]
        RH -->|"no"| PROP[proposed_rubric_weights.json]
    end

    SL --> PP
    PUB --> YT
    UW -->|"weights"| CF
    REJ -->|"lessons"| WS

    style Research fill:#E3F2FD,stroke:#1565C0
    style Production fill:#FFF3E0,stroke:#E65100
    style Learning fill:#E8F5E9,stroke:#2E7D32
```

## Five-Level Loop Architecture

```mermaid
graph LR
    subgraph L0["L0: Self-Repair (seconds)"]
        L0A[Bad JSON / Blender error] --> L0B[Re-ask or fix shot]
    end
    subgraph L1["L1: Refinement (minutes)"]
        L1A[Script / Shot / Render] --> L1B[Critic ⇄ Reviser]
    end
    subgraph L2["L2: Production (hours)"]
        L2A[Full video pipeline] --> L2B["⏸ Human approval"]
    end
    subgraph L3["L3: Learning (days)"]
        L3A[Real metrics] --> L3B[Update Beta weights]
    end
    subgraph L4["L4: Meta (weekly)"]
        L4A[Critic vs reality] --> L4B[Calibrate rubrics]
    end

    L0 --> L1 --> L2 --> L3 --> L4

    style L0 fill:#FFEBEE,stroke:#C62828
    style L1 fill:#FFF3E0,stroke:#E65100
    style L2 fill:#FFFDE7,stroke:#F9A825
    style L3 fill:#E8F5E9,stroke:#2E7D32
    style L4 fill:#E3F2FD,stroke:#1565C0
```

## Data Flow

```mermaid
graph TD
    subgraph External["External Data Sources"]
        YTAPI[YouTube Data API v3]
        GT[Google Trends]
        AZ[Amazon Best Sellers]
        TRANS[youtube-transcript-api]
    end

    subgraph Databases["SQLite Databases"]
        HDB[(harness.db)]
        MDB[(memory.db)]
        KGDB[(kg.db)]
        CPDB[(checkpoints.db)]
    end

    subgraph AI["AI Services"]
        WRITER["Claude Sonnet 5.5 (Writer)"]
        CRITIC["Claude Opus 5.5 (Critic)"]
        FAST["Claude Haiku 5.5 (Fast)"]
        VISION["Claude Sonnet 5.5 (Vision)"]
        TTS["Sarvam AI Bulbul v3 (TTS)"]
    end

    subgraph Render["Render Pipeline"]
        BLENDER["Blender 5.2 LTS (headless)"]
        FFMPEG[FFmpeg]
    end

    YTAPI --> HDB
    GT --> HDB
    AZ --> HDB
    TRANS --> MDB
    
    WRITER --> |scripts| HDB
    CRITIC --> |scores| MDB
    FAST --> |extraction| KGDB
    VISION --> |QA| HDB
    TTS --> |voice| FFMPEG
    
    BLENDER --> |frames| FFMPEG
    FFMPEG --> |final.mp4| HDB

    style External fill:#E3F2FD,stroke:#1565C0
    style Databases fill:#FFF3E0,stroke:#E65100
    style AI fill:#F3E5F5,stroke:#6A1B9A
    style Render fill:#E8F5E9,stroke:#2E7D32
```

## Compliance Pipeline

```mermaid
graph LR
    S[Script] --> PC[precheck]
    PC --> BC{banned claims?}
    BC -->|yes| FAIL1[❌ Block]
    BC -->|no| CC{claims match facts?}
    CC -->|no| FAIL2[❌ Block]
    CC -->|yes| DC{disclosure present?}
    DC -->|no| FAIL3[❌ Block]
    DC -->|yes| EC{excluded category?}
    EC -->|yes| FAIL4[❌ Block]
    EC -->|no| PASS[✅ Proceed]
    
    PASS --> GATE[Hard Gate before publish]
    GATE --> HUMAN["⏸ Human reviews everything"]

    style FAIL1 fill:#FFCDD2,stroke:#C62828
    style FAIL2 fill:#FFCDD2,stroke:#C62828
    style FAIL3 fill:#FFCDD2,stroke:#C62828
    style FAIL4 fill:#FFCDD2,stroke:#C62828
    style PASS fill:#C8E6C9,stroke:#2E7D32
    style HUMAN fill:#BBDEFB,stroke:#1565C0
```
