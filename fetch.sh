#!/bin/sh
set -eu
mkdir -p artifacts
for version in v1 v2; do
    sha=$(git rev-parse "$version.0.0")
    if [ ! -f "artifacts/$version.tar.gz" ]; then
        gh release download "$version.0.0" -p "$version.tar.gz" -D artifacts
    fi
    (cd artifacts && shasum -a 256 -c "../evidence/$version.sha256")
    docker load -i "artifacts/$version.tar.gz"
    config=$(cut -d: -f2 "evidence/$version.id")
    test "$(tar -xOzf "artifacts/$version.tar.gz" "blobs/sha256/$config" | shasum -a 256 | cut -d" " -f1)" = "$config"
    docker image inspect "submissions:$version" --format "{{.Id}}" > "artifacts/$version.local"
    test "$(docker image inspect "submissions:$version" --format '{{index .Config.Labels "org.opencontainers.image.revision"}}')" = "$sha"
done
