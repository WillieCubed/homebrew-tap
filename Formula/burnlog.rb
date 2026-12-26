class Burnlog < Formula
  desc "Single-binary profiler for AI coding agent spend, context bloat, and ROI"
  homepage "https://github.com/WillieCubed/burnlog"
  url "https://github.com/WillieCubed/burnlog/releases/download/v1.1.1/burnlog-v1.1.1-x86_64-unknown-linux-gnu.tar.gz"
  sha256 "15bce427ba7cf499436bf901e5f3b9dd8488b4c4f807ba59b27dbad9304bac4d"
  license "MIT"

  on_macos do
    on_arm do
      url "https://github.com/WillieCubed/burnlog/releases/download/v1.1.1/burnlog-v1.1.1-aarch64-apple-darwin.tar.gz"
      sha256 "880f7f29243a795a7df7e8934c8c52c3b96fc0fb55ab5383e858f2f201369309"
    end

    on_intel do
      url "https://github.com/WillieCubed/burnlog/releases/download/v1.1.1/burnlog-v1.1.1-x86_64-apple-darwin.tar.gz"
      sha256 "cbac517e82df3634000d401a19e6ae0cb82f2302c9f27ac8b1a6047155d7e08f"
    end
  end

  on_linux do
    depends_on arch: :x86_64
  end

  def install
    bin.install "burnlog"
  end

  test do
    assert_match "1.1.1", shell_output("#{bin}/burnlog --version")
  end
end
