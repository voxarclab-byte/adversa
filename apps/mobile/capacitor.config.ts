import type { CapacitorConfig } from "@capacitor/cli";

const hosted = process.env.HOSTED_CONSOLE_URL || "https://adversa-eight.vercel.app";

const config: CapacitorConfig = {
  appId: "com.ramprakash.adversa",
  appName: "Adversa",
  webDir: "www",
  server: hosted
    ? { url: hosted, androidScheme: "https", iosScheme: "https", cleartext: false }
    : { androidScheme: "https", iosScheme: "https" },
  plugins: {
    SplashScreen: { launchAutoHide: true, backgroundColor: "#000000" },
    PushNotifications: { presentationOptions: ["badge", "sound"] },
  },
};

export default config;
