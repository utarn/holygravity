# HolyGravity — language/compiler toolchain environment for login shells.
# shellcheck shell=sh
#
# The same PATH and environment are exported by the Dockerfile ENV so non-login
# s6 services and `docker exec` processes see them too. This file only exists so
# interactive login shells (including ttyd's `bash -l`) agree with the image ENV.
export PATH="/home/dev/.local/bin:/usr/local/go/bin:/usr/local/cargo/bin:/opt/flutter/bin:${PATH}"
export CARGO_HOME=/usr/local/cargo
export DOTNET_ROOT=/usr/share/dotnet
export DOTNET_CLI_TELEMETRY_OPTOUT=1
export DOTNET_NOLOGO=1
export DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1
export FLUTTER_SUPPRESS_ANALYTICS=true
export DART_SUPPRESS_ANALYTICS=true
