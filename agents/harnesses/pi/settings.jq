# Pi owns mutable state; replace only our Sol-pi pin and model defaults.
# [D-PI-WEB]
.defaultProvider = "openai"
| .defaultModel = "gpt-6.2-sol"
| .packages = ((.packages // []) | map(select(
    (if type == "string" then . else .source end
      | test("^(git:)?(https://)?github\\.com/NVlabs/SoL-Pi(\\.git)?(@|$)")) | not
  )) + [
    "git:github.com/NVlabs/SoL-Pi@219568034fa54ed121ede80961655e33dfb9d0e3"
  ])
