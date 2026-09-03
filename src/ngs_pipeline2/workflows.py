from __future__ import annotations

import shlex
from dataclasses import dataclass
from pathlib import Path

from .models import RunRequest


@dataclass(frozen=True)
class Step:
    name: str
    command: tuple[str, ...]
    outputs: tuple[Path, ...] = ()


def _q(value: Path | str) -> str:
    return shlex.quote(str(value))


def find_fastqs(directory: Path) -> tuple[Path, ...]:
    """Return readable FASTQ files using either common gzip suffix."""
    suffixes = (".fastq.gz", ".fq.gz")
    candidates = tuple(sorted(path for path in directory.iterdir() if path.name.endswith(suffixes)))
    unreadable = tuple(path for path in candidates if not path.is_file())
    if unreadable:
        names = ", ".join(path.name for path in unreadable)
        raise ValueError(
            f"FASTQ file(s) are not readable inside the container: {names}. "
            "If these are symbolic links, bind-mount their target directory as well."
        )
    return candidates


def _fastqs(request: RunRequest, sample: str) -> tuple[Path, ...]:
    directory = request.data_root / sample / request.input_dir
    if not directory.is_dir():
        raise ValueError(f"FASTQ directory does not exist: {directory}")
    files = find_fastqs(directory)
    expected = 2 if request.read_type == "paired" else 1
    if len(files) != expected:
        raise ValueError(
            f"{directory} must contain exactly {expected} .fastq.gz or .fq.gz file(s); "
            f"found {len(files)}"
        )
    return files


def _preprocess(request: RunRequest, sample: str) -> tuple[list[Step], tuple[Path, ...]]:
    base = request.data_root / sample
    fastqs = _fastqs(request, sample)
    raw_qc = base / "fastqc_raw"
    trim_dir = base / "fastp"
    trim_qc = base / "fastqc_trimmed"
    common = ["--thread", str(request.threads), "--trim_poly_g",
              "--json", str(trim_dir / f"{sample}.fastp.json"),
              "--html", str(trim_dir / f"{sample}.fastp.html")]
    if request.read_type == "paired":
        trimmed = (trim_dir / f"{sample}_R1.trimmed.fastq.gz", trim_dir / f"{sample}_R2.trimmed.fastq.gz")
        fastp = ("fastp", "--in1", str(fastqs[0]), "--in2", str(fastqs[1]),
                 "--out1", str(trimmed[0]), "--out2", str(trimmed[1]),
                 "--detect_adapter_for_pe", *common)
    else:
        trimmed = (trim_dir / f"{sample}.trimmed.fastq.gz",)
        fastp = ("fastp", "--in1", str(fastqs[0]), "--out1", str(trimmed[0]), *common)
    steps = [
        Step("fastqc_raw", ("fastqc", "--threads", str(request.threads), "--outdir", str(raw_qc), *(str(x) for x in fastqs))),
        Step("fastp", fastp, trimmed),
        Step("fastqc_trimmed", ("fastqc", "--threads", str(request.threads), "--outdir", str(trim_qc), *(str(x) for x in trimmed))),
    ]
    return steps, trimmed


def build_steps(request: RunRequest, sample: str, reference: dict[str, str]) -> list[Step]:
    required_keys = {
        "sat-rnaseq": {"bowtie2_index", "satellite_gtf"},
        "rna-seq": {"star_index", "rsem_index"},
        "atac-seq": {"bowtie2_index"},
        "sat-atacseq": {"bowtie2_index", "satellite_gtf"},
    }[request.workflow]
    missing = sorted(required_keys.difference(reference))
    if missing:
        raise ValueError(f"Reference '{request.reference}' cannot run {request.workflow}; missing: {', '.join(missing)}")
    steps, reads = _preprocess(request, sample)
    base = request.data_root / sample
    threads = str(request.threads)

    if request.workflow == "sat-rnaseq":
        bam = base / "bowtie2" / f"{sample}.sorted.bam"
        read_args = f"-1 {_q(reads[0])} -2 {_q(reads[1])}" if len(reads) == 2 else f"-U {_q(reads[0])}"
        pipe = f"bowtie2 --very-sensitive --threads {threads} -x {_q(reference['bowtie2_index'])} {read_args} | samtools sort -@ {threads} -o {_q(bam)} -"
        count = base / "satCounter" / f"{sample}.satellite.counts.txt"
        paired = ("-p", "--countReadPairs") if request.read_type == "paired" else ()
        steps.extend([
            Step("bowtie2", ("bash", "-o", "pipefail", "-c", pipe), (bam,)),
            Step("bam_index", ("samtools", "index", "-@", threads, str(bam)), (Path(f"{bam}.bai"),)),
            Step("satellite_counts", ("featureCounts", "-T", threads, "-t", "Satellite", "-g", "gene_id", *paired,
                                      "-a", reference["satellite_gtf"], "-o", str(count), str(bam)), (count,)),
        ])
    elif request.workflow == "rna-seq":
        prefix = base / "star" / f"{sample}."
        transcript_bam = Path(f"{prefix}Aligned.toTranscriptome.out.bam")
        star = ("STAR", "--runMode", "alignReads", "--genomeDir", reference["star_index"],
                "--readFilesCommand", "gunzip", "-c", "--readFilesIn", *(str(x) for x in reads),
                "--outFilterMultimapNmax", "20", "--outSAMtype", "BAM", "SortedByCoordinate",
                "--quantMode", "TranscriptomeSAM", "--runThreadN", threads, "--outFileNamePrefix", str(prefix))
        output_prefix = base / "rsem" / f"{sample}."
        paired = ("--paired-end",) if request.read_type == "paired" else ()
        gene_result = Path(f"{output_prefix}genes.results")
        steps.extend([
            Step("star", star, (transcript_bam,)),
            Step("rsem", ("rsem-calculate-expression", "--bam", "--alignments", "--num-threads", threads,
                          "--estimate-rspd", "--calc-ci", "--no-bam-output", *paired,
                          "--strandedness", reference.get("strandedness", "none"), str(transcript_bam),
                          reference["rsem_index"], str(output_prefix)), (gene_result,)),
        ])
    elif request.workflow in {"atac-seq", "sat-atacseq"}:
        bam = base / "bowtie2" / f"{sample}.sorted.bam"
        read_args = f"-1 {_q(reads[0])} -2 {_q(reads[1])}" if len(reads) == 2 else f"-U {_q(reads[0])}"
        options = "--local --very-sensitive --no-mixed --no-discordant -X 700" if request.workflow == "atac-seq" else "--very-sensitive"
        pipe = f"bowtie2 {options} --threads {threads} -x {_q(reference['bowtie2_index'])} {read_args} | samtools sort -@ {threads} -o {_q(bam)} -"
        steps.extend([
            Step("bowtie2", ("bash", "-o", "pipefail", "-c", pipe), (bam,)),
            Step("bam_index", ("samtools", "index", "-@", threads, str(bam)), (Path(f"{bam}.bai"),)),
        ])
        if request.workflow == "sat-atacseq":
            count = base / "satCounter" / f"{sample}.satellite.counts.txt"
            paired = ("-p", "--countReadPairs") if request.read_type == "paired" else ()
            steps.append(Step("satellite_counts", ("featureCounts", "-T", threads, "-t", "Satellite", "-g", "gene_id", *paired,
                                                         "-a", reference["satellite_gtf"], "-o", str(count), str(bam)), (count,)))
        else:
            peaks = base / "macs2" / f"{sample}_peaks.narrowPeak"
            fmt = "BAMPE" if request.read_type == "paired" else "BAM"
            steps.append(Step("macs2", ("macs2", "callpeak", "-t", str(bam), "-f", fmt, "-g", "hs",
                                               "-n", sample, "--outdir", str(base / "macs2")), (peaks,)))
    else:
        raise ValueError(f"Unsupported workflow: {request.workflow}")
    return steps
