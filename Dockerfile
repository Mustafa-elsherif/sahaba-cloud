# The simulator and the commands. The trace is fetched at run time and checked against its digest.
FROM python:3.13-slim AS build
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev make && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY Makefile pyproject.toml README.md LICENSE ./
COPY csrc ./csrc
COPY src ./src
RUN make && pip wheel --no-deps --wheel-dir /wheels .

FROM python:3.13-slim
RUN useradd --create-home --uid 10001 sahaba
COPY --from=build /src/sahaba-sim /usr/local/bin/sahaba-sim
COPY --from=build /wheels /wheels
RUN pip install --no-cache-dir /wheels/*.whl && rm -rf /wheels
USER sahaba
WORKDIR /home/sahaba
ENTRYPOINT ["sahaba"]
CMD ["--help"]
