# Build from a checkout of jazzbox35/iter's artemis-bot branch.
FROM swipl:10.0.2

ARG PETTA_REF=df313cd9c509276a1121cd25176cba347db09341
ARG OMEGA_REF=c48855cb9e49ef3577e78e596973216b98112d07

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential ca-certificates git openssh-client python3-dev python3-venv \
    && rm -rf /var/lib/apt/lists/*

RUN git init /PeTTa \
    && git -C /PeTTa remote add origin https://github.com/trueagi-io/PeTTa.git \
    && git -C /PeTTa fetch --depth 1 origin "$PETTA_REF" \
    && git -C /PeTTa checkout --detach FETCH_HEAD \
    && git init /PeTTa/repos/Omega \
    && git -C /PeTTa/repos/Omega remote add origin https://github.com/jazzbox35/Omega.git \
    && git -C /PeTTa/repos/Omega fetch --depth 1 origin "$OMEGA_REF" \
    && git -C /PeTTa/repos/Omega checkout --detach FETCH_HEAD \
    && ln -s ../repos/Omega/lib_nal.metta /PeTTa/lib/lib_nal.metta

ENV VIRTUAL_ENV=/opt/iter-venv \
    PATH=/opt/iter-venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1

RUN python3 -m venv "$VIRTUAL_ENV" \
    && python -m pip install --no-cache-dir openai chromadb ddgs /PeTTa \
    && python -c 'import chromadb, openai, petta; from ddgs import DDGS; import janus_swi; assert janus_swi.query_once("true")["truth"]' \
    && swipl -q -g 'use_module(library(janus)),py_call(builtins:len([1,2]),2)' -t halt

RUN useradd --create-home --user-group --shell /bin/bash iter \
    && ln -s /PeTTa /home/iter/PeTTa \
    && ln -s /PeTTa/repos/iter /home/iter/iter \
    && mkdir -p /PeTTa/chroma_db /PeTTa/repos/mettaclaw/memory \
    && chown -R iter:iter /PeTTa

WORKDIR /PeTTa/repos/iter
COPY --chown=iter:iter LICENSE iter.py tui.py utils.py launch-iter.sh prompt.txt reprogramming.txt ./
COPY --chown=iter:iter channels/ ./channels/
COPY --chown=iter:iter tools/ ./tools/
COPY --chown=iter:iter transformations/ ./transformations/
COPY --chown=iter:iter skills/openssh_github_access/ ./skills/openssh_github_access/

RUN mkdir -p memory skills metta \
    && chown iter:iter . memory skills metta \
    && ln -s "$VIRTUAL_ENV" .venv

ENV HOME=/home/iter
USER iter

RUN python -c 'from tools.metta import run; output = run("!(+ 1 2)"); print(output); assert "3" in output.split() and "[STDERR]" not in output'

ENTRYPOINT ["/usr/bin/env", "bash", "/PeTTa/repos/iter/launch-iter.sh"]
