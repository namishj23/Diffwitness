# Base image for sandbox tests. Pinned by digest so every build starts from the same bytes.
FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76
USER 65532:65532
