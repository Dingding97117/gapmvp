#!/usr/bin/env python3
"""Generate 20 synthetic, text-based English PDFs for the MVP-1 demo corpus.

The documents are deliberately labelled as synthetic and are not real
publications.  They contain Abstract, Method, Data, Results, Limitations and
Future Work sections so the Mock provider can extract verifiable quotes.
reportlab is a development-only dependency; the running application never
imports it.
"""

import argparse
from pathlib import Path
from typing import Any, Dict, List
from xml.sax.saxutils import escape

try:
    from reportlab.lib.enums import TA_JUSTIFY
    from reportlab.lib.pagesizes import LETTER
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import (
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
    )
except ImportError:  # pragma: no cover - developer guidance
    raise SystemExit(
        "reportlab 未安装。请在 mvp 目录执行："
        "pip install -r requirements-dev.txt"
    )


PAPERS: List[Dict[str, str]] = [
    {
        "slug": "retrieval_augmented_question_answering",
        "title": "Retrieval-Augmented Question Answering under Distribution Shift",
        "question": "This study investigates whether retrieval-augmented question answering remains robust when the retrieval corpus differs from the evaluation corpus.",
        "method": "We propose a two-stage retriever-reader model that re-ranks passages with a domain-aware scoring function.",
        "data": "We use a dataset of 48,000 open-domain questions paired with evidence passages from three corpora.",
        "results": "Results show that domain-aware re-ranking improves exact match by 4.8 points under distribution shift, while latency increases by 12 percent.",
        "limitation": "A key limitation is that the evaluation covers only English questions and a single reader architecture.",
        "future": "Future work should test multilingual corpora and adaptive retrieval budgets in interactive settings.",
        "context": "Open-domain question answering systems increasingly depend on external evidence, yet retrieval quality can degrade when domains change.",
        "related": "Prior work studies dense retrieval, passage re-ranking, and reader calibration, often assuming matched training and test distributions.",
    },
    {
        "slug": "low_resource_machine_translation",
        "title": "Curriculum Fine-Tuning for Low-Resource Machine Translation",
        "question": "This study examines how transfer learning affects translation quality for low-resource language pairs.",
        "method": "We propose a curriculum-based fine-tuning strategy that gradually mixes synthetic and authentic parallel sentences.",
        "data": "The dataset contains 120,000 parallel sentences across four low-resource language pairs, supplemented by back-translated text.",
        "results": "Results show that curriculum fine-tuning improves BLEU by 2.6 points on average and reduces severe mistranslations.",
        "limitation": "A key limitation is that human evaluation covered only 300 sampled sentences per language pair.",
        "future": "Future work should evaluate document-level consistency and speech translation pipelines.",
        "context": "Low-resource translation remains difficult because parallel data are scarce and domain coverage is uneven.",
        "related": "Related studies compare transfer learning, back-translation, and multilingual pretraining under limited supervision.",
    },
    {
        "slug": "clinical_note_summarization",
        "title": "Evidence-Aware Summarization of Clinical Notes",
        "question": "This study investigates whether evidence-aware decoding improves the factual consistency of clinical note summaries.",
        "method": "We propose an encoder-decoder model with sentence-level evidence gates and a consistency-aware training objective.",
        "data": "We use a dataset of 18,400 de-identified discharge notes linked to structured medication and diagnosis records.",
        "results": "Results show that evidence gates reduce unsupported statements by 31 percent while preserving summary readability.",
        "limitation": "A key limitation is that the dataset comes from a single hospital system and may not represent other care settings.",
        "future": "Future work should evaluate clinician trust and prospective deployment with external validation sites.",
        "context": "Clinical documentation is lengthy and repetitive, which motivates automatic summaries for care teams.",
        "related": "Prior summarization studies focus on fluency and compression, while clinical safety requires explicit factual grounding.",
    },
    {
        "slug": "recommender_cold_start",
        "title": "Contrastive Item Representations for Cold-Start Recommendation",
        "question": "This study examines whether contrastive item representations improve recommendation when interaction data are sparse.",
        "method": "We propose a contrastive learning objective that aligns item text, visual features, and collaborative signals.",
        "data": "We use a dataset of 2.1 million user-item interactions and 310,000 item descriptions from an e-commerce platform.",
        "results": "Results show that the contrastive model improves NDCG at ten by 7.2 percent for cold-start items.",
        "limitation": "A key limitation is that the evaluation relies on offline logs and does not measure long-term user satisfaction.",
        "future": "Future work should run online experiments and study fairness across small merchants.",
        "context": "Recommender systems struggle when new items receive few interactions and collaborative signals are weak.",
        "related": "Related work combines content features with matrix factorization, but few studies isolate the cold-start regime.",
    },
    {
        "slug": "graph_fraud_detection",
        "title": "Temporal Graph Learning for Financial Fraud Detection",
        "question": "This study investigates how temporal graph learning can detect fraudulent transactions without relying on delayed labels.",
        "method": "We propose a temporal graph network that combines transaction sequences with neighbourhood aggregation and label propagation.",
        "data": "We use a dataset of 6.3 million transactions from a payment platform, with labels confirmed by manual review.",
        "results": "Results show that the temporal model improves precision at recall 0.8 by 9.4 percent over static graph baselines.",
        "limitation": "A key limitation is that confirmed fraud labels are rare and may under-represent emerging fraud patterns.",
        "future": "Future work should study concept drift and human-in-the-loop review under adversarial behaviour.",
        "context": "Financial fraud evolves quickly, and detection models must balance false alarms against delayed investigations.",
        "related": "Prior work applies graph neural networks to fraud, but often ignores the timing of edges and labels.",
    },
    {
        "slug": "federated_learning_privacy",
        "title": "Privacy Accounting for Federated Learning with Heterogeneous Clients",
        "question": "This study examines whether differential privacy accounting remains reliable when clients have heterogeneous data and availability.",
        "method": "We propose a per-client privacy accountant that tracks participation, clipping, and noise across asynchronous rounds.",
        "data": "We use a dataset of 900,000 handwritten digit images partitioned across 1,200 simulated clients with non-identical distributions.",
        "results": "Results show that the proposed accountant tightens privacy bounds by 18 percent while maintaining accuracy within one point.",
        "limitation": "A key limitation is that client availability is simulated and may not capture real network and incentive dynamics.",
        "future": "Future work should validate the accountant in cross-device deployments with adversarial clients.",
        "context": "Federated learning protects raw data locality, but repeated updates can still leak information about clients.",
        "related": "Existing studies analyze central differential privacy, while asynchronous participation complicates privacy accounting.",
    },
    {
        "slug": "code_generation_llm",
        "title": "Execution-Guided Repair of Large Language Model Code",
        "question": "This study investigates whether execution feedback can repair generated code without degrading readability.",
        "method": "We propose a repair loop that combines unit-test failures, static analysis, and a constrained edit model.",
        "data": "We use a dataset of 2,800 programming problems with hidden and public tests spanning five languages.",
        "results": "Results show that execution-guided repair resolves 38 percent of failing programs and improves pass at one.",
        "limitation": "A key limitation is that hidden tests are unavailable during repair and may reward superficial fixes.",
        "future": "Future work should study human review, security vulnerabilities, and repository-level context.",
        "context": "Large language models generate plausible code, yet many programs fail basic execution tests.",
        "related": "Related studies evaluate code synthesis with unit tests, but few analyze iterative repair traces.",
    },
    {
        "slug": "human_ai_design_collaboration",
        "title": "Human-AI Collaboration in Early-Stage Product Design",
        "question": "This study examines how generative AI suggestions shape designers' exploration and decision making.",
        "method": "We propose a mixed-method study combining a controlled design task with interviews and interaction-log analysis.",
        "data": "The dataset includes 36 design sessions with 24 professional designers and 410 recorded design decisions.",
        "results": "Results show that diverse AI suggestions increase explored alternatives but can anchor final choices.",
        "limitation": "A key limitation is the short task duration and the small sample of professional designers.",
        "future": "Future work should examine longitudinal team workflows and disagreement between human and AI critiques.",
        "context": "Generative tools are entering design practice, raising questions about creativity, ownership, and oversight.",
        "related": "Prior human-AI studies focus on productivity, while fewer examine how suggestions change exploration behaviour.",
    },
    {
        "slug": "educational_chatbot",
        "title": "Scaffolded Feedback in Educational Chatbots",
        "question": "This study investigates whether scaffolded hints improve learning outcomes compared with direct answers.",
        "method": "We propose a chatbot policy that estimates learner uncertainty and selects hints, examples, or explanations.",
        "data": "We use a dataset of 1,450 middle-school mathematics sessions with pre-tests, post-tests, and chat logs.",
        "results": "Results show that scaffolded hints improve delayed post-test scores by 0.31 standard deviations.",
        "limitation": "A key limitation is that the study covers one subject and a twelve-week observation window.",
        "future": "Future work should test transfer across subjects and investigate teacher dashboards.",
        "context": "Educational chatbots can provide immediate help, but direct answers may reduce productive struggle.",
        "related": "Related work studies intelligent tutoring and hint sequencing, often without conversational interfaces.",
    },
    {
        "slug": "remote_sensing_crop_yield",
        "title": "Multi-Modal Remote Sensing for Crop Yield Estimation",
        "question": "This study examines whether combining optical and radar imagery improves crop yield estimates across regions.",
        "method": "We propose a multi-modal temporal model that fuses Sentinel-1 and Sentinel-2 observations with weather features.",
        "data": "We use a dataset of 3,200 field plots across four regions, with yield measurements from combine harvesters.",
        "results": "Results show that the fused model reduces root mean squared error by 14 percent compared with optical-only baselines.",
        "limitation": "A key limitation is that field boundaries and management practices differ across regions and years.",
        "future": "Future work should evaluate transfer to unseen climates and integrate farmer-reported practices.",
        "context": "Timely yield estimates support food security planning, but cloud cover limits optical remote sensing.",
        "related": "Prior studies use vegetation indices or radar alone, while multi-modal fusion remains underexplored.",
    },
    {
        "slug": "speech_emotion_recognition",
        "title": "Cross-Corpus Speech Emotion Recognition with Adversarial Alignment",
        "question": "This study investigates whether adversarial alignment improves speech emotion recognition across corpora.",
        "method": "We propose an adversarial training scheme that aligns speaker and corpus representations while preserving emotion cues.",
        "data": "We use a dataset of 42 hours of speech from three corpora with categorical emotion labels.",
        "results": "Results show that adversarial alignment improves unweighted average recall by 5.1 points on unseen corpora.",
        "limitation": "A key limitation is that emotion labels are culturally dependent and annotation agreement is moderate.",
        "future": "Future work should study continuous affect dimensions and multilingual corpora.",
        "context": "Speech emotion models often fail when applied to new speakers, recording conditions, or languages.",
        "related": "Domain adaptation studies reduce speaker mismatch, but corpus-level shifts remain a major challenge.",
    },
    {
        "slug": "causal_inference_epidemiology",
        "title": "Targeted Learning for Observational Epidemiologic Studies",
        "question": "This study examines whether targeted learning improves effect estimates under model misspecification.",
        "method": "We propose a doubly robust estimator that combines machine learning nuisance models with targeted updating.",
        "data": "We use a dataset of 145,000 patient records from a national health registry with treatment and outcome variables.",
        "results": "Results show that targeted learning reduces bias relative to parametric regression in simulation and cohort analyses.",
        "limitation": "A key limitation is that unmeasured confounding cannot be excluded in observational data.",
        "future": "Future work should incorporate sensitivity analysis and external validation cohorts.",
        "context": "Observational studies inform public health decisions when randomized trials are infeasible.",
        "related": "Prior work compares propensity scores and doubly robust estimators, but few report calibration under misspecification.",
    },
    {
        "slug": "explainable_credit_scoring",
        "title": "Counterfactual Explanations for Credit Scoring Models",
        "question": "This study investigates whether counterfactual explanations help applicants understand and challenge credit decisions.",
        "method": "We propose a constrained counterfactual generator that respects monotonic feature constraints and actionability.",
        "data": "We use a dataset of 58,000 loan applications with anonymized features and decision outcomes.",
        "results": "Results show that actionable counterfactuals increase comprehension scores but can reveal proxy discrimination.",
        "limitation": "A key limitation is that the user study includes a small sample and no real lending consequences.",
        "future": "Future work should evaluate regulatory compliance and long-term applicant behaviour.",
        "context": "Automated credit decisions require explanations that are accurate, actionable, and fair.",
        "related": "Explainable AI studies often optimize fidelity, while credit regulation emphasizes recourse and non-discrimination.",
    },
    {
        "slug": "multi_agent_reinforcement_learning",
        "title": "Communication Efficiency in Multi-Agent Reinforcement Learning",
        "question": "This study examines whether learned communication protocols remain efficient when agents join or leave during training.",
        "method": "We propose a gated communication policy with agent dropout and a sparsity penalty.",
        "data": "We use a simulated environment suite with cooperative navigation and resource allocation tasks.",
        "results": "Results show that gated communication matches baseline returns while reducing messages by 43 percent.",
        "limitation": "A key limitation is that the evaluation relies on simulation and does not include human teammates.",
        "future": "Future work should study ad hoc teamwork and communication under bandwidth failures.",
        "context": "Multi-agent systems must coordinate under partial observability and limited communication.",
        "related": "Related studies learn discrete messages, but few test dynamic team composition.",
    },
    {
        "slug": "scientific_document_clustering",
        "title": "Citation-Aware Clustering of Scientific Documents",
        "question": "This study investigates whether citation context improves topic clustering of scientific documents.",
        "method": "We propose a graph clustering method that combines citation context embeddings with document abstracts.",
        "data": "We use a dataset of 260,000 papers and 4.7 million citation contexts from an open bibliographic index.",
        "results": "Results show that citation-aware clustering improves normalized mutual information by 8.7 percent over abstract-only baselines.",
        "limitation": "A key limitation is that citation practices vary by field and may bias cluster boundaries.",
        "future": "Future work should evaluate temporal drift and multilingual citation contexts.",
        "context": "Scientific fields evolve quickly, and document clustering supports literature review and research mapping.",
        "related": "Prior work clusters abstracts or keywords, often overlooking the function of citations.",
    },
    {
        "slug": "personality_aware_dialogue",
        "title": "Personality-Aware Dialogue with Consistency Constraints",
        "question": "This study examines whether explicit personality constraints improve the consistency of open-domain dialogue agents.",
        "method": "We propose a constrained decoding approach that tracks persona traits and penalizes contradictory responses.",
        "data": "We use a dataset of 95,000 multi-turn dialogues annotated with persona traits and consistency labels.",
        "results": "Results show that constrained decoding reduces contradictions by 27 percent while maintaining response diversity.",
        "limitation": "A key limitation is that personality annotations come from crowd workers and may be noisy.",
        "future": "Future work should study long-term user relationships and cultural variation in persona expression.",
        "context": "Dialogue agents often sound coherent within a turn but drift across a long conversation.",
        "related": "Related studies condition on persona sentences, but few enforce consistency during decoding.",
    },
    {
        "slug": "iot_anomaly_detection",
        "title": "Unsupervised Anomaly Detection for Industrial IoT Sensors",
        "question": "This study investigates whether unsupervised anomaly detection can handle sensor drift in industrial settings.",
        "method": "We propose a reconstruction model with adaptive thresholds and drift-aware memory updates.",
        "data": "We use a dataset of 14 months of sensor readings from 72 machines across three factories.",
        "results": "Results show that drift-aware updates improve recall by 11 percent at a fixed false alarm rate.",
        "limitation": "A key limitation is that maintenance logs are incomplete and some anomalies remain unlabelled.",
        "future": "Future work should incorporate causal diagnosis and technician feedback.",
        "context": "Industrial sensors generate high-volume streams, and early anomaly detection can prevent costly downtime.",
        "related": "Prior methods assume stationary sensor behaviour, which is often violated by aging equipment.",
    },
    {
        "slug": "fairness_hiring_algorithms",
        "title": "Auditing Fairness in Algorithmic Hiring",
        "question": "This study examines whether intersectional audits reveal fairness failures missed by single-attribute metrics.",
        "method": "We propose an audit framework that combines synthetic resumes, counterfactual perturbations, and subgroup calibration tests.",
        "data": "We use a dataset of 1.2 million anonymized job applications and 180,000 recruiter decisions.",
        "results": "Results show that intersectional audits surface disparity patterns that aggregate metrics conceal.",
        "limitation": "A key limitation is that the data reflect historical hiring decisions and cannot identify causal discrimination.",
        "future": "Future work should study audit transparency and legal standards across jurisdictions.",
        "context": "Hiring algorithms are increasingly used for screening, raising concerns about bias and accountability.",
        "related": "Fairness studies often report one protected attribute at a time, while intersectional effects remain underexamined.",
    },
    {
        "slug": "protein_function_prediction",
        "title": "Structure-Aware Protein Function Prediction",
        "question": "This study investigates whether predicted protein structure improves function annotation for poorly characterized sequences.",
        "method": "We propose a graph neural network that fuses sequence embeddings with predicted residue contact graphs.",
        "data": "We use a dataset of 87,000 protein sequences with curated function labels and predicted structures.",
        "results": "Results show that structure-aware fusion improves macro F1 by 6.4 points for sequences with weak sequence similarity.",
        "limitation": "A key limitation is that predicted structures contain errors that propagate into function predictions.",
        "future": "Future work should quantify uncertainty and evaluate experimental validation.",
        "context": "Protein function annotation is essential for biology, but many sequences lack experimental characterization.",
        "related": "Prior methods rely on sequence similarity or language models, while structural information is often unused.",
    },
    {
        "slug": "urban_mobility_forecasting",
        "title": "Multi-Scale Forecasting of Urban Mobility Demand",
        "question": "This study examines whether multi-scale graph models improve short-term mobility demand forecasts across city districts.",
        "method": "We propose a hierarchical graph model that combines district-level demand with road-segment flows.",
        "data": "We use a dataset of 11 months of trip records and road network features from a large metropolitan area.",
        "results": "Results show that the hierarchical model reduces mean absolute error by 9.8 percent during peak hours.",
        "limitation": "A key limitation is that the evaluation excludes disruptive events such as floods and strikes.",
        "future": "Future work should incorporate event calendars and test transfer across cities.",
        "context": "Urban mobility forecasting supports transit planning, pricing, and emergency response.",
        "related": "Related work models either district demand or road flow, while cross-scale dependencies are rarely tested.",
    },
]


def _footer(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillGray(0.45)
    canvas.drawString(
        0.9 * inch,
        0.55 * inch,
        "Synthetic research article for MVP-1 demo corpus - not a real publication | Page {}".format(
            doc.page
        ),
    )
    canvas.restoreState()


def _styles() -> Dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "SampleTitle",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=16,
            leading=20,
            spaceAfter=8,
            alignment=0,
        ),
        "meta": ParagraphStyle(
            "SampleMeta",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11,
            textColor="#555555",
            spaceAfter=4,
        ),
        "h1": ParagraphStyle(
            "SampleH1",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=12.5,
            leading=15,
            spaceBefore=8,
            spaceAfter=5,
        ),
        "body": ParagraphStyle(
            "SampleBody",
            parent=base["BodyText"],
            fontName="Helvetica",
            fontSize=10,
            leading=14,
            alignment=TA_JUSTIFY,
            spaceAfter=6,
        ),
    }


def _paragraph(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(text), style)


def build_pdf(output_path: Path, paper: Dict[str, str], index: int) -> None:
    styles = _styles()
    abstract = " ".join(
        [
            paper["question"],
            paper["method"],
            paper["data"],
            paper["results"],
            paper["limitation"],
        ]
    )
    document = SimpleDocTemplate(
        str(output_path),
        pagesize=LETTER,
        leftMargin=0.9 * inch,
        rightMargin=0.9 * inch,
        topMargin=0.9 * inch,
        bottomMargin=0.85 * inch,
        title=paper["title"],
        author="Synthetic Demo Corpus",
        subject="MVP-1 sample document (synthetic, not a real publication)",
    )
    story = [
        _paragraph(paper["title"], styles["title"]),
        _paragraph(
            "Demo Author A, Demo Author B | Synthetic Sample Corpus | 2025",
            styles["meta"],
        ),
        _paragraph(
            "This document is synthetic and was generated for software testing. "
            "It does not describe real research, real authors, or real findings.",
            styles["meta"],
        ),
        Spacer(1, 6),
        _paragraph("Abstract", styles["h1"]),
        _paragraph(abstract, styles["body"]),
        _paragraph(
            "Keywords: synthetic corpus, reproducibility, evidence chain, "
            "machine learning, evaluation",
            styles["meta"],
        ),
        _paragraph("1 Introduction", styles["h1"]),
        _paragraph(
            paper["context"]
            + " We motivate the study with a review of prior evidence and a "
            "clear problem statement.",
            styles["body"],
        ),
        _paragraph(
            "The contribution of this synthetic article is to provide text "
            "sections that a document parser can extract and a rule-based "
            "provider can summarize.",
            styles["body"],
        ),
        PageBreak(),
        _paragraph("2 Related Work", styles["h1"]),
        _paragraph(
            paper["related"]
            + " We compare assumptions, datasets, and evaluation practices "
            "across these lines of work.",
            styles["body"],
        ),
        _paragraph(
            "Across these studies, evaluation choices vary substantially, "
            "which limits direct comparison of reported results.",
            styles["body"],
        ),
        _paragraph("3 Method", styles["h1"]),
        _paragraph(
            paper["method"]
            + " We document hyperparameters, preprocessing, and implementation "
            "details to support replication.",
            styles["body"],
        ),
        _paragraph(
            "The pipeline is trained with early stopping and evaluated with "
            "fixed random seeds. Two baselines are tuned on a validation split.",
            styles["body"],
        ),
        _paragraph("4 Data", styles["h1"]),
        _paragraph(
            paper["data"]
            + " We report dataset statistics, inclusion criteria, and "
            "preprocessing decisions.",
            styles["body"],
        ),
        _paragraph(
            "Sensitive fields are removed before analysis, and all splits are "
            "constructed at the level of the sampling unit.",
            styles["body"],
        ),
        PageBreak(),
        _paragraph("5 Results", styles["h1"]),
        _paragraph(
            paper["results"]
            + " We compare against two baselines and report mean scores over "
            "five runs.",
            styles["body"],
        ),
        _paragraph(
            "Ablation results suggest that the gains are not driven by a "
            "single component, although variance across runs remains visible.",
            styles["body"],
        ),
        _paragraph("6 Discussion", styles["h1"]),
        _paragraph(
            "The findings are consistent with the view that evaluation context "
            "matters as much as model architecture. Practical deployment "
            "requires monitoring after release.",
            styles["body"],
        ),
        _paragraph("7 Limitations", styles["h1"]),
        _paragraph(
            paper["limitation"]
            + " These constraints affect the scope of our claims and require "
            "cautious interpretation.",
            styles["body"],
        ),
        _paragraph(
            "The study does not establish long-term effects, and the sample "
            "may under-represent underrepresented groups.",
            styles["body"],
        ),
        _paragraph("8 Future Work", styles["h1"]),
        _paragraph(
            paper["future"]
            + " Replication with larger and more diverse samples is needed.",
            styles["body"],
        ),
    ]
    document.build(
        story, onFirstPage=_footer, onLaterPages=_footer
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate the 20 synthetic sample PDFs for MVP-1."
    )
    parser.add_argument(
        "--out",
        default=str(Path(__file__).resolve().parent.parent / "data" / "samples"),
        help="Output directory (default: mvp/data/samples)",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=len(PAPERS),
        help="Number of PDFs to generate (1-20, default 20)",
    )
    args = parser.parse_args()
    count = max(1, min(int(args.count), len(PAPERS)))
    output_dir = Path(args.out).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    for index, paper in enumerate(PAPERS[:count], start=1):
        filename = "sample_{:02d}_{}.pdf".format(index, paper["slug"])
        path = output_dir / filename
        build_pdf(path, paper, index)
        print("generated {}".format(path))
    print(
        "done: {} synthetic PDFs in {}".format(count, output_dir)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
