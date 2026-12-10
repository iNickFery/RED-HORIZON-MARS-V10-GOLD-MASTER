# RED HORIZON V10 GOLD MASTER — Reproducible Ubuntu 26.04 Studio Container
# Includes: Rust Toolchain (5 compiled & tested engines), Blender 4.3.2 Headless, FFmpeg, Vazirmatn & Python Science
FROM ubuntu:26.04

ENV DEBIAN_FRONTEND=noninteractive \
    BLENDER_VERSION=4.3.2 \
    PATH="/root/.cargo/bin:/opt/blender:${PATH}"

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl xz-utils ca-certificates build-essential pkg-config \
    ffmpeg fontconfig fonts-dejavu-core fonts-vazirmatn espeak-ng \
    python3 python3-pip python3-numpy python3-matplotlib \
    libxi6 libxxf86vm1 libxfixes3 libxrender1 libgl1 libegl1 \
    libxkbcommon0 libsm6 libice6 \
    && rm -rf /var/lib/apt/lists/* \
    && fc-cache -f

RUN pip3 install --break-system-packages --no-cache-dir edge-tts || true

# Install Rust Toolchain
RUN curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y

# Install Headless Blender 4.3.2
RUN mkdir -p /opt/blender \
    && curl -fSL "https://download.blender.org/release/Blender4.3/blender-${BLENDER_VERSION}-linux-x64.tar.xz" \
       | tar -xJ --strip-components=1 -C /opt/blender

WORKDIR /workspace
COPY . /workspace

# Pre-compile & verify all 5 Rust engines with unit tests
RUN cd /workspace/rust_engine \
    && RUSTFLAGS="-C target-cpu=x86-64-v3" cargo build --release --workspace \
    && cargo test --workspace

CMD ["bash", "scripts/local_smoke_test.sh", "5", "2k"]
