export interface AboutSectionConfig {
  missionStatement: string;
  signature: string;
  paragraphs: [string, string];
  videoUrl: string;
}

export const DEFAULT_ABOUT_CONFIG: AboutSectionConfig = {
  missionStatement:
    "We built this platform with a single purpose to eliminate operational chaos and restore balance to your daily business routine",
  signature: "S.P.D",
  paragraphs: [
    "I Was Exhausted By Software That Demanded More Effort Than It Actually Saved. That Is Why We Engineered An Autonomous Architecture That Operates Silently In The Background.",
    "Your Business Should Serve Your Life, Not Consume It. Let Our Algorithms Handle The Heavy Lifting, So You Can Focus On The Vision.",
  ],
  videoUrl:
    "https://res.cloudinary.com/daklr2whx/video/upload/v1778602552/track-video_2_s9lp53.mp4",
};
