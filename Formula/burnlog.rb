class Burnlog < Formula
  desc "Single-binary profiler for AI coding agent spend, context bloat, and ROI"
  homepage "https://github.com/WillieCubed/burnlog"
  url "https://github.com/WillieCubed/burnlog/releases/download/v1.2.1/burnlog-v1.2.1-x86_64-unknown-linux-gnu.tar.gz"
  sha256 "39ced86b9372abbd17148bec671b87743449a822de74b2b417091833c95d9cce"
  license "MIT"

  on_macos do
    on_arm do
      url "https://github.com/WillieCubed/burnlog/releases/download/v1.2.1/burnlog-v1.2.1-aarch64-apple-darwin.tar.gz"
      sha256 "638bdf5259bc81a881b5cc53ed08e7a0d7445ae9ff1a4daea68937201869f970"
    end

    on_intel do
      url "https://github.com/WillieCubed/burnlog/releases/download/v1.2.1/burnlog-v1.2.1-x86_64-apple-darwin.tar.gz"
      sha256 "e607daf9e3862a08a97dd084e28522f427aec274dc0caf44c815cba9c8c37db1"
    end
  end

  on_linux do
    depends_on arch: :x86_64
  end

  def install
    bin.install "burnlog"
  end

  test do
    assert_match "1.2.1", shell_output("#{bin}/burnlog --version")
  end
end
