/** @type {import('next').NextConfig} */
const nextConfig = {
  // Enable React strict mode for development
  reactStrictMode: true,
  
  // Disable telemetry
  telemetry: false,
  
  // Configure for standalone output (useful for Docker)
  // output: 'standalone',
  
  // Environment variables available at build time
  env: {
    NEXT_PUBLIC_API_URL: process.env.NEXT_PUBLIC_ANALYTICS_API_URL || 'http://localhost:8000',
  },
}

module.exports = nextConfig

