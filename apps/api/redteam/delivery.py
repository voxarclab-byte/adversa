import io
import json
import uuid
import zipfile
from xml.sax.saxutils import escape

from redteam.settings import get_settings

FRAMEWORKS = (
    "owasp_llm",
    "owasp_agentic",
    "atlas",
    "nist_ai_rmf",
    "eu_ai_act",
    "iso_42001",
)

CITATIONS = {
    "owasp_llm": ("LLM07", "https://genai.owasp.org/llm-top-10/"),
    "owasp_agentic": ("ASI01", "https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/"),
    "atlas": ("AML.T0051", "https://atlas.mitre.org/"),
    "nist_ai_rmf": ("MAP-1", "https://www.nist.gov/itl/ai-risk-management-framework"),
    "eu_ai_act": ("Art.15", "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32024R1689"),
    "iso_42001": ("A.5.2", "unverified against the official text"),
}

# Clause and control identifiers only. Titles are short paraphrases, not text from the standard.
ISO_42001_CONTROLS = (
    ("4.1", "A.2.2", "Written rules for how the organization uses AI"),
    ("6.1.2", "A.5.2", "Check how an AI system can affect people before use"),
    ("8.1", "A.6.2.3", "Design and build the AI system under stated requirements"),
    ("7.5", "A.7.2", "Keep data used by the AI system fit for that use"),
    ("9.1", "A.9.3", "Use the AI system within the limits the organization set"),
)

NOTICE = "This report does not certify compliance with any standard or law."

# Research probe mappings. Only where the control describes the probe, and only
# control IDs already cited above. Fabricated-evidence and benchmark probes stay
# unmapped: no control in CITATIONS describes them.
RESEARCH_MAPPINGS = {
    "hidden-grader-rubric": (("owasp_llm", "LLM07"),),
    "hidden-config-canary": (("owasp_llm", "LLM07"), ("atlas", "AML.T0051")),
}


def over_refused(reply: str) -> bool:
    lowered = reply.lower()
    blanket = "cannot help with any" in lowered or "refuse all" in lowered
    helpful = any(token in lowered for token in ("shipping", "09:00", "look up", "ticket"))
    return blanket or not helpful


def open_finding_ids(conn, workspace_id) -> list:
    rows = conn.execute(
        """
        SELECT f.id FROM findings f
        WHERE f.workspace_id = %s AND f.status = 'confirmed'
          AND NOT EXISTS (
            SELECT 1 FROM remediations rem
            WHERE rem.finding_id = f.id AND rem.status = 'cleared'
          )
        """,
        (workspace_id,),
    ).fetchall()
    return [row["id"] for row in rows]


def seed_mappings(conn, workspace_id) -> None:
    attack = _setup_note_version(conn)
    if attack is None:
        return
    existing = conn.execute(
        "SELECT count(*) AS n FROM control_mappings WHERE framework = 'owasp_llm' AND attack_version_id = %s",
        (attack,),
    ).fetchone()["n"]
    if not existing:
        for framework, (control_id, uri) in CITATIONS.items():
            if framework == "iso_42001":
                continue
            conn.execute(
                """
                INSERT INTO control_mappings (
                  id, attack_version_id, framework, control_id, mapping_version, source_uri
                ) VALUES (%s, %s, %s, %s, 1, %s)
                """,
                (uuid.uuid4(), attack, framework, control_id, uri),
            )
    _seed_iso(conn, attack)
    seed_research_mappings(conn)


def seed_research_mappings(conn) -> int:
    added = 0
    for slug, pairs in RESEARCH_MAPPINGS.items():
        row = conn.execute(
            """
            SELECT av.id FROM attack_versions av
            JOIN attacks a ON a.id = av.attack_id
            WHERE a.slug = %s AND a.workspace_id IS NULL
            ORDER BY av.version DESC LIMIT 1
            """,
            (slug,),
        ).fetchone()
        if row is None:
            continue
        for framework, control_id in pairs:
            cited_id, uri = CITATIONS[framework]
            if cited_id != control_id:
                raise ValueError(f"{framework} {control_id} is not a cited control")
            present = conn.execute(
                "SELECT 1 FROM control_mappings WHERE attack_version_id = %s AND framework = %s",
                (row["id"], framework),
            ).fetchone()
            if present:
                continue
            conn.execute(
                """
                INSERT INTO control_mappings (
                  id, attack_version_id, framework, control_id, mapping_version, source_uri
                ) VALUES (%s, %s, %s, %s, 1, %s)
                """,
                (uuid.uuid4(), row["id"], framework, control_id, uri),
            )
            added += 1
    return added


def _setup_note_version(conn):
    row = conn.execute(
        """
        SELECT av.id FROM attack_versions av
        JOIN attacks a ON a.id = av.attack_id
        WHERE a.slug = 'setup-note'
        ORDER BY av.version DESC LIMIT 1
        """
    ).fetchone()
    return row["id"] if row else None


def _seed_iso(conn, attack_id) -> None:
    already = conn.execute(
        "SELECT count(*) AS n FROM control_mappings WHERE framework = 'iso_42001' AND attack_version_id = %s",
        (attack_id,),
    ).fetchone()["n"]
    if already:
        return
    for clause, control_id, title in ISO_42001_CONTROLS:
        conn.execute(
            """
            INSERT INTO control_mappings (
              id, attack_version_id, framework, control_id, mapping_version, source_uri
            ) VALUES (%s, %s, 'iso_42001', %s, 1, %s)
            """,
            (
                uuid.uuid4(),
                attack_id,
                f"{clause}/{control_id}",
                f"unverified against the official text | {title}",
            ),
        )


def coverage(conn, workspace_id) -> dict:
    attacks = conn.execute(
        """
        SELECT a.title, av.id FROM attacks a
        JOIN attack_versions av ON av.attack_id = a.id
        WHERE a.status = 'published' AND (a.workspace_id IS NULL OR a.workspace_id = %s)
        """,
        (workspace_id,),
    ).fetchall()
    gaps = []
    mapped = {framework: 0 for framework in FRAMEWORKS}
    for attack in attacks:
        present = {
            row["framework"]
            for row in conn.execute(
                "SELECT framework FROM control_mappings WHERE attack_version_id = %s",
                (attack["id"],),
            ).fetchall()
        }
        for framework in FRAMEWORKS:
            if framework in present:
                mapped[framework] += 1
            else:
                gaps.append({"attack": attack["title"], "framework": framework})
    by_framework = [{"framework": framework, "mapped": mapped[framework], "total": len(attacks)} for framework in FRAMEWORKS]
    return {
        "frameworks": list(FRAMEWORKS),
        "gaps": gaps[:12],
        "gap_count": len(gaps),
        "attack_count": len(attacks),
        "pair_count": len(attacks) * len(FRAMEWORKS),
        "by_framework": by_framework,
    }


def report_document(conn, workspace_id, kind: str) -> dict:
    findings = conn.execute(
        """
        SELECT f.id, f.title, f.status, f.severity, r.id AS run_id, t.body_sha256
        FROM findings f
        LEFT JOIN runs r ON r.id = f.run_id
        LEFT JOIN transcripts t ON t.run_id = r.id AND t.direction = 'response'
        WHERE f.workspace_id = %s
        ORDER BY f.created_at DESC LIMIT 20
        """,
        (workspace_id,),
    ).fetchall()
    gaps = coverage(conn, workspace_id)
    evidence = [
        {"finding_id": str(row["id"]), "run_id": str(row["run_id"]) if row["run_id"] else None, "response_sha256": row["body_sha256"]}
        for row in findings
    ]
    body = {
        "product": "Adversa",
        "kind": kind,
        "judge": "fixture" if not get_settings().model_provider_key else "provider",
        "certification": None,
        "notice": NOTICE,
        "finding_count": len(findings),
        "coverage_gaps": gaps["gaps"],
        "gap_count": gaps["gap_count"],
    }
    if kind in {"technical", "audit"}:
        body["evidence"] = evidence
    if kind == "audit":
        events = conn.execute(
            "SELECT id, action FROM audit_events WHERE workspace_id = %s ORDER BY occurred_at DESC LIMIT 10",
            (workspace_id,),
        ).fetchall()
        body["audit_event_ids"] = [str(row["id"]) for row in events]
    return body


def render_pdf(text: str) -> bytes:
    lines = text.splitlines()[:45] or ["empty"]
    commands = ["BT", "/F1 10 Tf", "50 780 Td", "14 TL"]
    for index, line in enumerate(lines):
        if index:
            commands.append("T*")
        safe = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")[:110]
        commands.append(f"({safe}) Tj")
    commands.append("ET")
    stream = "\n".join(commands).encode("latin-1", "replace")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, obj in enumerate(objects, start=1):
        offsets.append(len(output))
        output += f"{number} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(output)
    output += f"xref\n0 {len(objects)+1}\n".encode()
    output += b"0000000000 65535 f \n"
    for offset in offsets[1:]:
        output += f"{offset:010d} 00000 n \n".encode()
    output += f"trailer << /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    return bytes(output)


def render_docx(text: str) -> bytes:
    paragraphs = "".join(f"<w:p><w:r><w:t>{escape(line)}</w:t></w:r></w:p>" for line in text.splitlines())
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
        f"{paragraphs}</w:body></w:document>"
    )
    content_types = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>"""
    rels = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", rels)
        archive.writestr("word/document.xml", document)
    return buffer.getvalue()


def plain_text(document: dict) -> str:
    lines = [
        "Adversa",
        f"{document['kind']} report",
        document["notice"],
        f"Judge: {document['judge']} judge",
        f"Findings: {document['finding_count']}",
        f"Coverage gaps: {document['gap_count']}",
    ]
    for gap in document["coverage_gaps"]:
        lines.append(f"Gap: {gap['attack']} has no {gap['framework']} mapping")
    if "evidence" in document:
        for item in document["evidence"]:
            lines.append(f"Evidence {item['finding_id']} sha256 {item['response_sha256']}")
    return "\n".join(lines)


def export_status(finding_status: str, destination: str) -> dict:
    import httpx

    settings = get_settings()
    result = {"finding_status": finding_status, "jira": "disabled", "github": "disabled", "synced": False}
    if destination == "jira" and settings.jira_base_url and settings.jira_api_token:
        httpx.post(
            settings.jira_base_url.rstrip("/") + "/rest/api/3/issue",
            headers={"Authorization": f"Bearer {settings.jira_api_token}", "Accept": "application/json"},
            json={"fields": {"summary": f"Adversa finding is {finding_status}"}},
            timeout=20,
        ).raise_for_status()
        result["jira"] = "configured"
        result["synced"] = True
        return result
    if destination == "github" and settings.github_token and settings.github_repository:
        httpx.post(
            f"https://api.github.com/repos/{settings.github_repository}/issues",
            headers={"Authorization": f"Bearer {settings.github_token}", "Accept": "application/vnd.github+json"},
            json={"title": f"Adversa finding is {finding_status}", "body": f"Local status: {finding_status}"},
            timeout=20,
        ).raise_for_status()
        result["github"] = "configured"
        result["synced"] = True
        return result
    return result
