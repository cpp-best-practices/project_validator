- **A computed `$GITHUB_ENV` value is unknown** (#681): `NAME=$(echo … | sed …)` written to `$GITHUB_ENV` is no
  longer read as the literal `$(echo`; every `${{ env.NAME }}` substituting it is unknown.
