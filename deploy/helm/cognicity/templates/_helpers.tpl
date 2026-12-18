{{- define "cognicity.name" -}}{{ .Release.Name | trunc 40 | trimSuffix "-" }}{{- end -}}

{{- define "cognicity.labels" -}}
app.kubernetes.io/name: cognicity
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version }}
{{- end -}}

{{- define "cognicity.selector" -}}
app.kubernetes.io/instance: {{ .root.Release.Name }}
app.kubernetes.io/component: {{ .component }}
{{- end -}}

{{- define "cognicity.image" -}}{{ .Values.image.repository }}:{{ .Values.image.tag }}{{- end -}}

{{- define "cognicity.dbSecret" -}}
{{- if .Values.postgres.enabled -}}{{ include "cognicity.name" . }}-db
{{- else -}}{{ required "database.existingSecret is required when postgres.enabled is false" .Values.database.existingSecret }}
{{- end -}}
{{- end -}}

{{- define "cognicity.mqttUrl" -}}
{{- if .Values.mqtt.enabled -}}mqtt://{{ include "cognicity.name" . }}-mqtt:{{ .Values.mqtt.service.port }}
{{- else -}}{{ required "mqtt.url is required when mqtt.enabled is false" .Values.mqtt.url }}
{{- end -}}
{{- end -}}

{{/* Settings, database URL and Gemini key for every centre container. Only the key named
     GEMINI_API_KEY is read from the Gemini Secret, so other entries in it cannot override settings. */}}
{{- define "cognicity.env" -}}
envFrom:
  - configMapRef:
      name: {{ include "cognicity.name" . }}-settings
env:
  - name: GEMINI_API_KEY
    valueFrom:
      secretKeyRef:
        name: {{ .Values.gemini.existingSecret }}
        key: GEMINI_API_KEY
  - name: DATABASE_URL
    valueFrom:
      secretKeyRef:
        name: {{ include "cognicity.dbSecret" . }}
        key: DATABASE_URL
{{- end -}}

{{- define "cognicity.securityContext" -}}
allowPrivilegeEscalation: false
capabilities:
  drop: ["ALL"]
{{- end -}}

{{- define "cognicity.podSecurity" -}}
runAsNonRoot: true
runAsUser: 10001
fsGroup: 10001
{{- end -}}

{{/* Waits until the setup Job has migrated the database (and, with kb, loaded the knowledge base). */}}
{{- define "cognicity.waitForDb" -}}
- name: wait-for-database
  image: {{ include "cognicity.image" .root }}
  imagePullPolicy: {{ .root.Values.image.pullPolicy }}
  command: ["python", "-m", "cognicity.migrate", "--wait"{{ if .kb }}, "--kb"{{ end }}]
  {{- include "cognicity.env" .root | nindent 2 }}
  securityContext:
    {{- include "cognicity.securityContext" .root | nindent 4 }}
{{- end -}}

{{- define "cognicity.mediaVolume" -}}
- name: media
{{- if .Values.media.hostPath }}
  hostPath:
    path: {{ .Values.media.hostPath }}
    type: DirectoryOrCreate
{{- else }}
  persistentVolumeClaim:
    claimName: {{ include "cognicity.name" . }}-media
{{- end }}
{{- end -}}
