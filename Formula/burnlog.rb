class Burnlog < Formula
  desc "Single-binary profiler for AI coding agent spend, context bloat, and ROI"
  homepage "https://github.com/WillieCubed/burnlog"
  version "1.0.0"
  license "MIT"

  on_macos do
    on_arm do
      url "https://github.com/WillieCubed/burnlog/releases/download/v1.0.0/burnlog-v1.0.0-aarch64-apple-darwin.tar.gz"
      sha256 "8533bf35135487560084501031b856cbbc5e39a1e701ad368cf9b4a45a239f86"
    end

    on_intel do
      url "https://github.com/WillieCubed/burnlog/releases/download/v1.0.0/burnlog-v1.0.0-x86_64-apple-darwin.tar.gz"
      sha256 "9f2f41014be68eb1e4a8ad587b02b55964f6d0cc9f3bf7f06970d70f54bb6de5"
    end
  end

  on_linux do
    on_intel do
      url "https://github.com/WillieCubed/burnlog/releases/download/v1.0.0/burnlog-v1.0.0-x86_64-unknown-linux-gnu.tar.gz"
      sha256 "fdc1d522e34965c042a76e655b153f7f92cc2c8e6155864016292782a50615b2"
    end
  end

  def install
    bin.install "burnlog"
  end

  test do
    assert_match "1.0.0", shell_output("#{bin}/burnlog --version")
  end
end
