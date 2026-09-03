# NGS Pipeline 2

NGS Pipeline 2 is a container-first application for bulk RNA-seq, satellite
RNA-seq, ATAC-seq and satellite ATAC-seq. It provides both a browser interface
and a command-line interface backed by the same execution engine.

## Workflows

| Workflow | Main processing |
|---|---|
| `sat-rnaseq` | FastQC → fastp → Bowtie2 → samtools → featureCounts |
| `rna-seq` | FastQC → fastp → STAR → RSEM |
| `atac-seq` | FastQC → fastp → Bowtie2 → samtools → MACS2 |
| `sat-atacseq` | FastQC → fastp → Bowtie2 → samtools → featureCounts |

Every step writes its command, combined output and status under
`SAMPLE/logs/RUN_ID/`. Existing non-empty outputs can be reused after an
interrupted run.

## Quick start

Requirements: Docker Engine with Docker Compose v2.

```bash
git clone <repository-url> ngs_pipeline2
cd ngs_pipeline2
docker compose build
docker compose run --rm test
```

Create a local `.env` file or export the input and reference locations:

```bash
export NGS2_DATA_DIR=/absolute/path/to/analysis-data
export NGS2_REFERENCE_DIR=/absolute/path/to/reference-data
```

Edit `config/references.example.yaml` so that its container paths agree with
the layout below `NGS2_REFERENCE_DIR`.

Start the application:

```bash
docker compose up app
```

Open <http://localhost:8501>, choose a workflow and samples, and start the run.

## Input layout

```text
analysis-data/
├── Sample01/
│   └── raw/
│       ├── Sample01_R1.fastq.gz
│       └── Sample01_R2.fastq.gz
└── Sample02/
    └── raw/
        ├── Sample02_R1.fastq.gz
        └── Sample02_R2.fastq.gz
```

R1 and R2 are selected by natural filename sorting. Both `.fastq.gz` and
`.fq.gz` are accepted. Each paired sample input directory must contain exactly
two FASTQ files. Symbolic links are supported when their target paths are also
visible inside the container (bind-mount the target directory when needed).

## CLI

Run satellite RNA-seq:

```bash
docker compose run --rm runner run sat-rnaseq \
  --data-root /data \
  --samples Sample01 Sample02 \
  --input-dir raw \
  --read-type paired \
  --reference chm13v2.0 \
  --threads 10
```

Other workflow names are `rna-seq`, `atac-seq` and `sat-atacseq`.

Check installed tools:

```bash
docker compose run --rm runner check
```

## Reference data

Reference genomes and indexes are intentionally excluded from Git and the
Docker image. They can exceed 50 GB and should be mounted at `/references`.
Definitions live in `config/references.example.yaml`.

For satellite RNA-seq, at minimum provide:

```text
references/
├── bowtie2_index/chm13v2.0/chm13v2.0.*.bt2
└── gtf/chm13v2.0_censat_v2.1.gtf
```

For RNA-seq, provide STAR and RSEM indexes matching the same genome assembly
and annotation release.

## Local development

```bash
docker compose run --rm dev
pytest
```

Without Docker, install the Python application with:

```bash
python -m pip install -e .
ngs-pipeline2 --help
```

The external bioinformatics commands are still required for actual analyses.

## HPC

Build and publish the OCI image on a Docker-capable machine, then convert or
pull it with Apptainer on the cluster. Bind analysis data to `/data`, reference
data to `/references`, and a references YAML file to
`/app/config/references.yaml`.

### Build an Apptainer/Singularity image

Convert the locally built Docker image:

```bash
docker compose build runner
apptainer build ngs_pipeline2_0.1.0.sif \
  docker-daemon://ngs-pipeline2:0.1.0
```

Use `singularity` in place of `apptainer` on clusters that provide the former
command. SIF files are excluded from Git because they are large binary build
artifacts.

Check the software in the image directly:

```bash
apptainer exec --cleanenv ngs_pipeline2_0.1.0.sif \
  ngs-pipeline2 check
```

`ngs_pipeline2` (underscore) is also provided as an alias. The image can be
used as an executable; arguments after the SIF file are passed to the CLI:

```bash
apptainer run ngs_pipeline2_0.1.0.sif --help
apptainer run ngs_pipeline2_0.1.0.sif check
```

Run satellite RNA-seq on a cluster:

```bash
apptainer exec --cleanenv \
  --bind /absolute/path/to/analysis-data:/data \
  --bind /absolute/path/to/reference-data:/references:ro \
  --bind "$PWD/config/references.yaml:/app/config/references.yaml:ro" \
  ngs_pipeline2_0.1.0.sif \
  ngs-pipeline2 run sat-rnaseq \
    --data-root /data \
    --samples Sample01 Sample02 \
    --input-dir raw \
    --read-type paired \
    --reference chm13v2.0 \
    --threads 10
```

## Scope

Version 0.1.0 provides the application foundation and the four primary
workflows. More specialized legacy analysis commands can be migrated into the
same step runner without changing the Web UI or container interface.
