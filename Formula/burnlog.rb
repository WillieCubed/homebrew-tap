class Burnlog < Formula
  desc "Single-binary profiler for AI coding agent spend, context bloat, and ROI"
  homepage "https://github.com/WillieCubed/burnlog"
  url "https://github.com/WillieCubed/burnlog/releases/download/v1.1.0/burnlog-v1.1.0-x86_64-unknown-linux-gnu.tar.gz"
  sha256 "810ce78e76d836c71412c86c4ffc4e44b9513bdf899510eb6600b1cf78fd06b5"
  license "MIT"

  on_macos do
    on_arm do
      url "https://github.com/WillieCubed/burnlog/releases/download/v1.1.0/burnlog-v1.1.0-aarch64-apple-darwin.tar.gz"
      sha256 "6aa8ea453305fb9d613f5779435b44d51d9441f89d8a72d47cc10129bf4293c7"
    end

    on_intel do
      url "https://github.com/WillieCubed/burnlog/releases/download/v1.1.0/burnlog-v1.1.0-x86_64-apple-darwin.tar.gz"
      sha256 "c05e819629e19689979309ced1ea44c1da1a721b7e0b8d224737f18b48c46adb"
    end
  end

  on_linux do
    depends_on arch: :x86_64
  end

  def install
    bin.install "burnlog"
  end

  test do
    assert_match "1.1.0", shell_output("#{bin}/burnlog --version")
  end
end
