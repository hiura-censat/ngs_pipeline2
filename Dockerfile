FROM mambaorg/micromamba:1.5.8

LABEL org.opencontainers.image.title="ngs-pipeline2" \
      org.opencontainers.image.description="Web and CLI application for bulk NGS analysis"

ENV MAMBA_ROOT_PREFIX=/home/mambauser/micromamba \
    MAMBA_NO_BANNER=1 \
    NGS2_DATA_ROOT=/data \
    NGS2_REFERENCES=/app/config/references.yaml

USER root
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
       bash ca-certificates coreutils findutils gawk grep gzip sed procps \
    && rm -rf /var/lib/apt/lists/*

USER mambauser
COPY --chown=mambauser:users environment.yml /tmp/environment.yml
RUN micromamba install -y -n base -f /tmp/environment.yml \
    && micromamba clean --all --yes

WORKDIR /app
COPY --chown=mambauser:users pyproject.toml README.md LICENSE ./
COPY --chown=mambauser:users src ./src
COPY --chown=mambauser:users config ./config
COPY --chown=mambauser:users docker ./docker
COPY --chown=mambauser:users tests ./tests
RUN cp config/references.example.yaml config/references.yaml \
    && micromamba run -n base python -m pip install --no-cache-dir .

USER root
RUN chmod +x /app/docker/smoke-test.sh /app/docker/entrypoint.sh \
    && mkdir -p /data /references \
    && chown -R mambauser:users /data /references \
    && ln -sf /home/mambauser/micromamba/bin/ngs-pipeline2 /usr/local/bin/ngs-pipeline2 \
    && ln -sf /home/mambauser/micromamba/bin/ngs-pipeline2 /usr/local/bin/ngs_pipeline2

# Preserve the Micromamba environment for direct Apptainer/Singularity exec.
ENV PATH=/home/mambauser/micromamba/bin:${PATH}

USER mambauser
WORKDIR /data
EXPOSE 8501
ENTRYPOINT ["/app/docker/entrypoint.sh"]
CMD ["web"]
