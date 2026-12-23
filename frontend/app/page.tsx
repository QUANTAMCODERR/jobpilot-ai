import { Navbar } from "@/components/layout/Navbar";
import { Footer } from "@/components/layout/Footer";
import { HeroSection } from "@/components/landing/HeroSection";
import { FeaturesSection } from "@/components/landing/FeaturesSection";
import { AgentsSection } from "@/components/landing/AgentsSection";
import { SafetySection } from "@/components/landing/SafetySection";
import { CreatorSection } from "@/components/landing/CreatorSection";

export default function HomePage() {
  return (
    <div className="flex min-h-screen flex-col">
      <Navbar />
      <main className="flex-1">
        <HeroSection />
        <FeaturesSection />
        <AgentsSection />
        <SafetySection />
        <CreatorSection />
      </main>
      <Footer />
    </div>
  );
}