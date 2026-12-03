// Node-RED bramki A15 (IDMZ) labu v1 (T12). Zamknięta usługa: bez edytora i API admina.
// Od T25 bramka loguje się do A18 i A09 certyfikatem klienta (tls-config w flows.json, /certs/klient z make
// v1-certs), więc flows_cred.json jest pusty; credentialSecret:false zostaje, żeby Node-RED go nie szyfrował.
module.exports = {
    flowFile: "flows.json",
    credentialSecret: false,
    httpAdminRoot: false,
    httpNodeRoot: false,
    disableEditor: true,
    uiPort: 1880,
    logging: { console: { level: "info", metrics: false, audit: false } },
    exportGlobalContextKeys: false,
    functionExternalModules: false,
};
