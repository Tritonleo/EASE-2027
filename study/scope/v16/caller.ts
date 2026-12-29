// The library and the input files are real. This consumer only observes settlement.
import { ConfigFileResolver, EzloHub } from "./lib/cjs/index"

const serial = "demo-hub"
const resolver = new ConfigFileResolver("./fixture.json")

function record(branch: string, value: unknown): void {
  const payload = value instanceof Error ? "Error" : value instanceof EzloHub ? "EzloHub" : "record"
  const message = value instanceof Error ? value.message : ""
  console.log("RESULT " + JSON.stringify({branch, payload, message}))
}

if (process.argv[2] === "resolver") {
  resolver.credentials(serial).then(
    entry => record("resolver-" + entry.hubIdentity, entry),
    error => record("resolver-rejected", error)
  )
} else {
  EzloHub.createHub(serial, resolver).then(
    (hub: EzloHub) => record("fulfilled", hub),
    error => record("rejected", error)
  )
}
