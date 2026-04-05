"use client";

import { ChevronRightIcon } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import { FlickeringGrid } from "@/components/ui/flickering-grid";
import Galaxy from "@/components/ui/galaxy";
import { WordRotate } from "@/components/ui/word-rotate";
import { cn } from "@/lib/utils";

type HeroProps = {
  className?: string;
};

const HERO_WORDS: string[] = [
  "You Like Floyd?",
  "You Want MORE Floyd",
  "Floyd Blah Blah Blah",
  "Collect Gizmos",
  "Analyze Thingamajigs",
  "Generate I Don't Know Whats",
  "Vibe Slopping",
  "Generate Pork",
  "Generate Black Gold",
  "Generate Texas Tea",
  "Generate Generators",
  "Generate Oh Come On Already",
  "Organize Fingernail Collections",
  "Do Something Would You",
  "Learn Werdz",
  "Kill Me",
];

const WORKSPACE_HREF = "/workspace";
const CTA_LABEL = "Go Floyd Go";

export function Hero({ className }: HeroProps) {
  return (
    <div
      className={cn(
        "flex size-full flex-col items-center justify-center",
        className,
      )}
    >
      <div className="absolute inset-0 z-0 bg-black/40">
        <Galaxy
          mouseRepulsion={true}
          starSpeed={0.2}
          density={0.7}
          glowIntensity={0.50}
          twinkleIntensity={0.3}
          speed={0.3}
        />
      </div>
      <FlickeringGrid
        className="absolute inset-0 z-0 mask-[url(/images/deer.svg)] mask-size-[100vw] mask-center mask-no-repeat"
        squareSize={4}
        gridGap={4}
        color={"red"}
        maxOpacity={0.9}
        flickerChance={0.25}
      />
      <div className="container-md relative z-10 mx-auto flex h-screen flex-col items-center justify-center">
        <h1 className="flex items-center gap-2 text-4xl font-bold md:text-6xl">
          <WordRotate
            words={HERO_WORDS}
          />
          <div>with DeerFloyd</div>
        </h1>
        <p
          className="mt-8 scale-105 text-center text-2xl text-[#b8b8c0] text-shadow-sm"
        >
          An open-source SuperAgent harness that researches, codes, and creates.
          
          <br />
          With the help of Floyds, memories, tools, skills and more little Floyds, it
          handles
          <br />
          different levels of Floyd that would take 100s of Floyds to Floyd.
        </p>
        <Button asChild className="size-lg mt-8 scale-108" size="lg">
          <Link href={WORKSPACE_HREF} aria-label="Open workspace" className="flex items-center gap-2">
            <span className="text-md">{CTA_LABEL}</span>
            <ChevronRightIcon className="size-4" aria-hidden="true" />
          </Link>
        </Button>
      </div>
    </div>
  );
}
