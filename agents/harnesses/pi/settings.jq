# Pi owns mutable state; replace only our package identities and model defaults.
# Web tools come from Omarchy's Pi package, so retired pi-web-access is dropped.
# [D-PI-WEB]
.defaultProvider = "openai"
| .defaultModel = "gpt-6.1-sol"
| .packages = ((.packages // []) | map(select(
    (if type == "string" then . else .source end
      | test("^npm:(pi-web-access|sol-pi)(@|$)|^(git:)?(https://)?github\\.com/NVlabs/SoL-Pi(\\.git)?(@|$)")) | not
  )) + [
    "git:github.com/NVlabs/SoL-Pi@219568034fa54ed121ede80961655e33dfb9d0e3"
  ])
