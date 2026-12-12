#!/usr/bin/env bash
# Part 5: lab Root CA + ECDSA server certificate for portal.silkroad-edu.internal.
# A private CA (instead of a bare self-signed cert) lets curl verify the chain once the
# CA is trusted; curl -k still works if you prefer to skip verification.
source "$(dirname "$0")/common.sh"; need_root
PKI=/etc/edu-pki; install -d -m 700 "$PKI"; cd "$PKI"
if [[ ! -f ca.key ]]; then
  cat > ca.cnf <<'EOF'
[req]
distinguished_name = dn
prompt = no
x509_extensions = v3_ca
[dn]
CN = Silk Road Academy Lab Root CA
O = Silk Road Academy of Digital Arts
[v3_ca]
basicConstraints = critical,CA:TRUE
keyUsage = critical,keyCertSign,cRLSign
subjectKeyIdentifier = hash
EOF
  openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out ca.key
  openssl req -x509 -new -key ca.key -config ca.cnf -sha256 -days 825 -out ca.crt
fi
cat > server.ext <<EOF
basicConstraints = CA:FALSE
keyUsage = critical,digitalSignature
extendedKeyUsage = serverAuth
subjectAltName = DNS:${PORTAL},IP:${SVC_IP}
EOF
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out server.key
openssl req -new -key server.key -subj "/CN=${PORTAL}/O=Silk Road Academy of Digital Arts" -out server.csr
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial \
  -days 397 -sha256 -extfile server.ext -out server.crt
chmod 600 ./*.key
install -m 644 ca.crt /usr/local/share/ca-certificates/silkroad-lab-ca.crt
update-ca-certificates >/dev/null

# Copy to compose: dir 0700 root (host users cannot read), files mounted individually
# so the non-root nginx container (uid 101) can read them.
D="$REPO/compose/proxy/certs"; install -d -m 700 "$D"
install -m 644 server.crt "$D/server.crt"
install -m 644 server.key "$D/server.key"
openssl x509 -in server.crt -noout -subject -issuer -dates -ext subjectAltName
log "TLS certificate issued for ${PORTAL}"
