# Obrazy labu (T28): jedna definicja budowania dla make obrazy, CI i publikacji do GHCR.
# Zmienne z otoczenia: WT_REJESTR i WT_TAG (nazwy obrazów jak w compose), WT_CACHE=gha (cache GitHub
# Actions w CI), WT_ATTEST=tak (SBOM i provenance przy publikacji).
variable "WT_REJESTR" {
  default = "wood-tech"
}
variable "WT_TAG" {
  default = "dev"
}
variable "WT_CACHE" {
  default = ""
}
variable "WT_ATTEST" {
  default = ""
}

function "cache_z" {
  params = [nazwa]
  result = WT_CACHE == "gha" ? ["type=gha,scope=${nazwa}"] : []
}
function "cache_do" {
  params = [nazwa]
  result = WT_CACHE == "gha" ? ["type=gha,scope=${nazwa},mode=max"] : []
}

group "default" {
  targets = ["sim", "router", "atakujacy", "bramka"]
}

target "_wspolne" {
  labels = { "org.opencontainers.image.source" = "https://github.com/l3x1cn/Iot-Ot-Wood-Tech-CNC" }
  attest = WT_ATTEST == "tak" ? ["type=sbom", "type=provenance,mode=max"] : []
}

target "sim" {
  inherits   = ["_wspolne"]
  context    = "."
  dockerfile = "lab/obrazy/sim/Dockerfile"
  tags       = ["${WT_REJESTR}/sim:${WT_TAG}"]
  cache-from = cache_z("sim")
  cache-to   = cache_do("sim")
}

target "router" {
  inherits   = ["_wspolne"]
  context    = "lab/obrazy/router"
  tags       = ["${WT_REJESTR}/router:${WT_TAG}"]
  cache-from = cache_z("router")
  cache-to   = cache_do("router")
}

target "atakujacy" {
  inherits   = ["_wspolne"]
  context    = "lab/obrazy/atakujacy"
  tags       = ["${WT_REJESTR}/atakujacy:${WT_TAG}"]
  cache-from = cache_z("atakujacy")
  cache-to   = cache_do("atakujacy")
}

target "bramka" {
  inherits   = ["_wspolne"]
  context    = "lab/obrazy/bramka"
  tags       = ["${WT_REJESTR}/bramka:${WT_TAG}"]
  cache-from = cache_z("bramka")
  cache-to   = cache_do("bramka")
}
