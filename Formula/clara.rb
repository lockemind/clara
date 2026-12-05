# Clara's Homebrew formula. This repo is also the tap:
#   brew tap lockemind/clara https://github.com/lockemind/clara
#   brew trust lockemind/clara
#   brew install clara
#   clara setup
# The code goes in Homebrew's folder (libexec); `clara setup` builds the Python environment, models
# and menu link in ~/.local/share/clara, since a formula can't (ARCHITECTURE §2, "Homebrew").
class Clara < Formula
  desc "Record calls on macOS and transcribe them on-device (EN/PT, Whisper on MLX)"
  homepage "https://github.com/lockemind/clara"
  # Filled in at each release (ARCHITECTURE §2, "Releasing"): the tag's archive and its checksum.
  url "https://github.com/lockemind/clara/archive/refs/tags/v0.1.0.tar.gz"
  sha256 "b2dcf70b460e2d3d0559df44e8cd7cf5489761a54870ebbd37454bd37ec6f15c"
  license "MIT"
  head "https://github.com/lockemind/clara.git", branch: "main"

  depends_on arch: :arm64
  depends_on "ffmpeg"
  depends_on macos: :sonoma
  depends_on "python@3.12"

  APP_FILES = %w[
    clara clara-menu.sh record.py transcribe.py clara_config.py clara_status.py
    clara_providers.py clara_setup.py requirements.lock
  ].freeze

  def install
    libexec.install APP_FILES
    system "swiftc", "-O", "clara-audio.swift", "-o", libexec/"clara-audio"
    # The menu bar app, ad hoc signed here; `clara setup` installs it in ~/Applications and signs it
    # with the user's own certificate, which a formula can't reach (keychain) and must not share.
    system "bash", "menubar/build.sh", libexec
    # An archive has no git history: the release is the version.
    (libexec/"installed-version").write "clara #{version} (Homebrew, installed #{Time.now.strftime("%F")})\n"
    # Not a plain link: clara would follow it to the versioned Cellar folder, which `brew upgrade`
    # deletes, and `clara setup` would link the menu there. opt_libexec stays valid across upgrades.
    (bin/"clara").write_env_script libexec/"clara", CLARA_APP_DIR: opt_libexec
  end

  def caveats
    <<~EOS
      Clara records the other side of a call through BlackHole, a virtual audio device:
        brew install --cask blackhole-2ch
      (log out and back in if it doesn't show up). Then prepare Python, the models and the menu:
        clara setup
      The menu bar item needs SwiftBar (https://swiftbar.app).
    EOS
  end

  test do
    assert_match "clara #{version} (Homebrew", shell_output("#{bin}/clara --version")
  end
end
