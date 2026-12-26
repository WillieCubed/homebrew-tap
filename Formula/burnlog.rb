class Burnlog < Formula
  desc "Single-binary profiler for AI coding agent spend, context bloat, and ROI"
  homepage "https://github.com/WillieCubed/burnlog"
  url "https://github.com/WillieCubed/burnlog/releases/download/v1.2.0/burnlog-v1.2.0-x86_64-unknown-linux-gnu.tar.gz"
  sha256 "f2a0c31f04e21bea931da8a25dd51447b7ed9f55cca1779377c505c26bf0e065"
  license "MIT"

  on_macos do
    on_arm do
      url "https://github.com/WillieCubed/burnlog/releases/download/v1.2.0/burnlog-v1.2.0-aarch64-apple-darwin.tar.gz"
      sha256 "a7df79c825803c11668642e9561e56eff94d3ede5814ddd1b06a97307042df1e"
    end

    on_intel do
      url "https://github.com/WillieCubed/burnlog/releases/download/v1.2.0/burnlog-v1.2.0-x86_64-apple-darwin.tar.gz"
      sha256 "055ecc8b80d84ebe13f8e7adbfba2e43e0dc6090ccf1166d8bf44d9475516ac2"
    end
  end

  on_linux do
    depends_on arch: :x86_64
  end

  def install
    bin.install "burnlog"
  end

  test do
    assert_match "1.2.0", shell_output("#{bin}/burnlog --version")
  end
end
