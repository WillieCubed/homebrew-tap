class Burnlog < Formula
  desc "Single-binary profiler for AI coding agent spend, context bloat, and ROI"
  homepage "https://github.com/WillieCubed/burnlog"
  url "https://github.com/WillieCubed/burnlog/releases/download/v1.3.0/burnlog-v1.3.0-x86_64-unknown-linux-gnu.tar.gz"
  sha256 "ac1c0786843b3486292cd1b61b1d5d0092822fb7dd5326c26f1ef976de474184"
  license "MIT"

  on_macos do
    on_arm do
      url "https://github.com/WillieCubed/burnlog/releases/download/v1.3.0/burnlog-v1.3.0-aarch64-apple-darwin.tar.gz"
      sha256 "d1553a3f4566671f7263459669b7dea85f2e6d6018e3daedc3ed44558746e6d4"
    end

    on_intel do
      url "https://github.com/WillieCubed/burnlog/releases/download/v1.3.0/burnlog-v1.3.0-x86_64-apple-darwin.tar.gz"
      sha256 "ac1530b80cb49943e80b971e711726f8ce4d49d1cfd504e5638d883b9c4ebd6a"
    end
  end

  on_linux do
    depends_on arch: :x86_64
  end

  def install
    bin.install "burnlog"
  end

  test do
    assert_match "1.3.0", shell_output("#{bin}/burnlog --version")
  end
end
