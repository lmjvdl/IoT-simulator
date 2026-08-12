#!/bin/sh
set -eu

CERT_ROOT="/certs"
CA_DIR="${CERT_ROOT}/ca"
CA_DAYS="${CA_DAYS:-3650}"
CERT_DAYS="${CERT_DAYS:-825}"
KEEP_RUNNING="${KEEP_RUNNING:-0}"

mkdir -p "${CA_DIR}"

ensure_ca() {
  if [ -f "${CA_DIR}/ca.key" ] && [ -f "${CA_DIR}/ca.crt" ]; then
    if openssl x509 -checkend 0 -noout -in "${CA_DIR}/ca.crt" >/dev/null 2>&1; then
      echo "CA cert valid; reusing existing CA."
      return 0
    fi
  fi

  rm -f "${CA_DIR}/ca.key" "${CA_DIR}/ca.crt" "${CA_DIR}/ca.srl"
  openssl genrsa -out "${CA_DIR}/ca.key" 4096
  openssl req -x509 -new -nodes -key "${CA_DIR}/ca.key" \
    -sha256 -days "${CA_DAYS}" \
    -subj "/C=US/ST=Local/L=Local/O=simulator/OU=ca/CN=simulator-ca" \
    -out "${CA_DIR}/ca.crt"
  chmod 600 "${CA_DIR}/ca.key"
  chmod 644 "${CA_DIR}/ca.crt"
}

ensure_cert() {
  svc="$1"
  svc_dir="${CERT_ROOT}/${svc}"
  mkdir -p "${svc_dir}"

  cp "${CA_DIR}/ca.crt" "${svc_dir}/ca.crt"

  if [ -f "${svc_dir}/tls.key" ] && [ -f "${svc_dir}/tls.crt" ]; then
    if openssl x509 -checkend 0 -noout -in "${svc_dir}/tls.crt" >/dev/null 2>&1; then
      if openssl verify -CAfile "${CA_DIR}/ca.crt" "${svc_dir}/tls.crt" >/dev/null 2>&1; then
        echo "Cert valid for ${svc}; reusing."
        return 0
      fi
    fi
  fi

  rm -f "${svc_dir}/tls.key" "${svc_dir}/tls.csr" "${svc_dir}/tls.crt" "${svc_dir}/ext.cnf" "${svc_dir}/tls.pem"
  openssl genrsa -out "${svc_dir}/tls.key" 2048
  openssl req -new -key "${svc_dir}/tls.key" \
    -subj "/C=US/ST=Local/L=Local/O=simulator/OU=services/CN=${svc}" \
    -out "${svc_dir}/tls.csr"

  cat > "${svc_dir}/ext.cnf" <<EOF
basicConstraints = CA:FALSE
keyUsage = digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = DNS:${svc}
EOF

  openssl x509 -req -in "${svc_dir}/tls.csr" \
    -CA "${CA_DIR}/ca.crt" -CAkey "${CA_DIR}/ca.key" -CAcreateserial \
    -out "${svc_dir}/tls.crt" -days "${CERT_DAYS}" -sha256 \
    -extfile "${svc_dir}/ext.cnf"

  rm -f "${svc_dir}/tls.csr" "${svc_dir}/ext.cnf"

  if [ "${svc}" = "mongo" ]; then
    cat "${svc_dir}/tls.key" "${svc_dir}/tls.crt" > "${svc_dir}/tls.pem"
    chmod 600 "${svc_dir}/tls.pem"
  fi

  chmod 600 "${svc_dir}/tls.key"
  chmod 644 "${svc_dir}/tls.crt" "${svc_dir}/ca.crt"
  chown 999:999 "${svc_dir}/tls.key" "${svc_dir}/tls.crt" "${svc_dir}/ca.crt" || true
  if [ -f "${svc_dir}/tls.pem" ]; then
    chown 999:999 "${svc_dir}/tls.pem" || true
  fi
}

ensure_ca
ensure_cert "postgres"
ensure_cert "redis"
ensure_cert "mongo"

if [ "${KEEP_RUNNING}" = "1" ]; then
  echo "cert-manager ready. Keeping container alive."
  exec tail -f /dev/null
fi
