# infra/docker/app.Dockerfile
# Multi-stage Dockerfile for the Next.js Analytics Dashboard
# Build: docker build -f infra/docker/app.Dockerfile -t analytics-dashboard .

# =============================================================================
# Stage 1: Dependencies - install node modules
# =============================================================================
FROM node:20-alpine AS deps

WORKDIR /app

# Copy package files
COPY src/app/package*.json ./

# Install dependencies
RUN npm ci --only=production

# =============================================================================
# Stage 2: Build - compile Next.js application
# =============================================================================
FROM node:20-alpine AS builder

WORKDIR /app

# Copy dependencies from deps stage
COPY --from=deps /app/node_modules ./node_modules

# Copy application source
COPY src/app/ .

# Set environment variables for build
ENV NEXT_TELEMETRY_DISABLED=1
ENV NODE_ENV=production

# Build arguments for API URL (can be overridden at build time)
ARG NEXT_PUBLIC_ANALYTICS_API_URL=http://localhost:8000
ENV NEXT_PUBLIC_ANALYTICS_API_URL=$NEXT_PUBLIC_ANALYTICS_API_URL

# Build the application with standalone output
RUN npm run build

# =============================================================================
# Stage 3: Production - minimal runtime image (Node.js for SSR)
# =============================================================================
FROM node:20-alpine AS runner

WORKDIR /app

# Set environment
ENV NODE_ENV=production
ENV NEXT_TELEMETRY_DISABLED=1
ENV PORT=3000
ENV HOSTNAME="0.0.0.0"

# Create non-root user
RUN addgroup --system --gid 1001 nodejs && \
    adduser --system --uid 1001 nextjs

# Copy public assets
COPY --from=builder /app/public ./public

# Copy standalone build (if using output: 'standalone' in next.config.js)
# For standard build, copy .next and node_modules
COPY --from=builder --chown=nextjs:nodejs /app/.next ./.next
COPY --from=builder /app/node_modules ./node_modules
COPY --from=builder /app/package.json ./package.json

# Switch to non-root user
USER nextjs

# Expose port
EXPOSE 3000

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD wget --no-verbose --tries=1 --spider http://localhost:3000/ || exit 1

# Run Next.js
CMD ["npm", "start"]

# =============================================================================
# Alternative: Static export with nginx (uncomment to use)
# =============================================================================
# FROM nginx:alpine AS static
# 
# COPY --from=builder /app/out /usr/share/nginx/html
# COPY infra/docker/nginx.conf /etc/nginx/nginx.conf
# 
# RUN chown -R nginx:nginx /usr/share/nginx/html && \
#     chmod -R 755 /usr/share/nginx/html
# 
# EXPOSE 80
# 
# HEALTHCHECK --interval=30s --timeout=3s CMD wget --spider http://localhost/ || exit 1
# 
# CMD ["nginx", "-g", "daemon off;"]
