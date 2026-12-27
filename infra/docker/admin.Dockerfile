# Admin portal (apps/admin) as a standalone Next.js server. Build from the repository root:
#   docker build -f infra/docker/admin.Dockerfile -t bodyscript/admin:local .
FROM node:22-slim AS build
ENV NEXT_TELEMETRY_DISABLED=1
RUN corepack enable
WORKDIR /repo

# Dependencies first, so code-only changes reuse this layer
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml .npmrc ./
COPY apps/admin/package.json apps/admin/
COPY packages/ts/api-client/package.json packages/ts/api-client/
COPY packages/ts/brand/package.json packages/ts/brand/
RUN --mount=type=cache,id=pnpm,target=/root/.local/share/pnpm/store \
    pnpm install --frozen-lockfile --filter "@bodyscript/admin..."

COPY packages/ts/ packages/ts/
COPY apps/admin/ apps/admin/
RUN pnpm --filter @bodyscript/admin build

FROM node:22-slim
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
WORKDIR /app
COPY --from=build --chown=node:node /repo/apps/admin/.next/standalone ./
COPY --from=build --chown=node:node /repo/apps/admin/.next/static ./apps/admin/.next/static
COPY --from=build --chown=node:node /repo/apps/admin/public ./apps/admin/public
USER node
EXPOSE 3000
CMD ["node", "apps/admin/server.js"]
