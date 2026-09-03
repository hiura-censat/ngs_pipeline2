from __future__ import annotations

import json
import os
from pathlib import Path

import streamlit as st

from ngs_pipeline2.config import load_references
from ngs_pipeline2.models import RunRequest
from ngs_pipeline2.runner import run
from ngs_pipeline2.workflows import find_fastqs

DATA_ROOT = Path(os.environ.get("NGS2_DATA_ROOT", "/data"))
REFERENCES_FILE = Path(os.environ.get("NGS2_REFERENCES", "/app/config/references.yaml"))

st.set_page_config(page_title="NGS Pipeline 2", page_icon="🧬", layout="wide")
st.title("NGS Pipeline 2")
st.caption("Bulk RNA-seq、satellite RNA-seq、ATAC-seqを同じ画面から実行します。")

try:
    references = load_references(REFERENCES_FILE)
except Exception as exc:
    st.error(f"参照設定を読み込めません: {exc}")
    st.stop()

sample_candidates = sorted(path.name for path in DATA_ROOT.iterdir() if path.is_dir() and not path.name.startswith(".")) if DATA_ROOT.is_dir() else []

with st.sidebar:
    st.header("解析設定")
    workflow = st.selectbox("解析タイプ", ["sat-rnaseq", "rna-seq", "atac-seq", "sat-atacseq"])
    samples = st.multiselect("サンプル", sample_candidates)
    input_dir = st.text_input("FASTQサブディレクトリ", "raw")
    read_type = st.radio("リードタイプ", ["paired", "single"], horizontal=True)
    required_reference_keys = {
        "sat-rnaseq": {"bowtie2_index", "satellite_gtf"},
        "rna-seq": {"star_index", "rsem_index"},
        "atac-seq": {"bowtie2_index"},
        "sat-atacseq": {"bowtie2_index", "satellite_gtf"},
    }[workflow]
    compatible_references = sorted(name for name, values in references.items() if required_reference_keys <= values.keys())
    if not compatible_references:
        st.error(f"{workflow} に対応する参照設定がありません。")
        st.stop()
    reference = st.selectbox("参照ゲノム", compatible_references)
    threads = st.number_input("CPU", min_value=1, max_value=128, value=10)
    resume = st.checkbox("既存結果を再利用", value=True)
    start = st.button("解析を開始", type="primary", use_container_width=True)

st.subheader("入力確認")
if not sample_candidates:
    st.warning(f"{DATA_ROOT} にサンプルディレクトリがありません。")
elif samples:
    rows = []
    for sample in samples:
        directory = DATA_ROOT / sample / input_dir
        fastqs = find_fastqs(directory) if directory.is_dir() else ()
        rows.append({"sample": sample, "FASTQ": len(fastqs), "files": ", ".join(x.name for x in fastqs)})
    st.dataframe(rows, use_container_width=True, hide_index=True)
else:
    st.info("左側でサンプルを選択してください。")

if start:
    if not samples:
        st.error("サンプルを1つ以上選択してください。")
    else:
        request = RunRequest(workflow=workflow, data_root=DATA_ROOT, samples=tuple(samples), input_dir=input_dir,
                             read_type=read_type, reference=reference, threads=int(threads), resume=resume)
        try:
            with st.status("解析を実行しています", expanded=True) as status:
                st.write(f"Workflow: `{workflow}`")
                st.write(f"Samples: `{', '.join(samples)}`")
                result = run(request, references)
                status.update(label="解析が完了しました", state="complete")
            st.success("すべてのサンプルが完了しました。")
            st.json(result)
        except Exception as exc:
            st.error(f"解析に失敗しました: {exc}")

st.subheader("最近の実行ログ")
run_files = sorted(DATA_ROOT.glob("*/logs/*/run.json"), key=lambda path: path.stat().st_mtime, reverse=True)[:20]
for run_file in run_files:
    try:
        record = json.loads(run_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        continue
    with st.expander(f"{run_file.parts[-4]} — {record.get('workflow')} — {record.get('status')}"):
        st.code(str(run_file))
        st.json(record)
