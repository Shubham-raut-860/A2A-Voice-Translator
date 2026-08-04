import express from "express";
import path from "path";
import { createServer as createViteServer } from "vite";
import { GoogleGenAI } from "@google/genai";
import dotenv from "dotenv";

dotenv.config();

const ai = new GoogleGenAI({
  apiKey: process.env.GEMINI_API_KEY,
  httpOptions: {
    headers: {
      "User-Agent": "aistudio-build",
    },
  },
});

async function startServer() {
  const app = express();
  const PORT = 3000;

  app.use(express.json());

  // API constraints: Auto-detect source language & translate
  app.post("/api/translate", async (req, res) => {
    try {
      const { sourceText, sourceLang, targetLang } = req.body;

      if (!sourceText || !targetLang) {
        return res.status(400).json({ error: "Missing required fields" });
      }

      let detectedLang = sourceLang;
      let confidenceScore = null;
      let usingAutoDetect = sourceLang === "auto";

      const systemInstruction = `You are an expert translator. 
        If the source language is 'auto', first identify the language of the source text.
        Then, translate the text into the target language code: '${targetLang}'.
        Return ONLY a JSON response in the following format, without any markdown formatting or extra text:
        {
          "detectedLanguageCode": "en", // The identified source ISO 639-1 code if 'auto' was requested
          "confidenceScore": 0.95, // Confidence score (0-1) of the detection
          "translatedText": "The translated string here"
        }`;

      const response = await ai.models.generateContent({
        model: "gemini-3.5-flash",
        contents: `Source text: "${sourceText}"\nSource language: "${sourceLang}"\nTarget language: "${targetLang}"`,
        config: {
          systemInstruction,
          responseMimeType: "application/json",
        },
      });

      const resultText = response.text;
      if (!resultText) {
        throw new Error("Empty response from Gemini API");
      }

      const result = JSON.parse(resultText);

      res.json({
        translatedText: result.translatedText,
        detectedLang: usingAutoDetect ? result.detectedLanguageCode : sourceLang,
        confidenceScore: usingAutoDetect ? result.confidenceScore : null,
      });
    } catch (error) {
      console.error("Translation error:", error);
      res.status(500).json({ error: "Failed to translate text" });
    }
  });

  // Vite middleware for development
  if (process.env.NODE_ENV !== "production") {
    const vite = await createViteServer({
      server: { middlewareMode: true },
      appType: "spa",
    });
    app.use(vite.middlewares);
  } else {
    const distPath = path.join(process.cwd(), "dist");
    app.use(express.static(distPath));
    app.get("*", (req, res) => {
      res.sendFile(path.join(distPath, "index.html"));
    });
  }

  app.listen(PORT, "0.0.0.0", () => {
    console.log(`Server running on http://localhost:${PORT}`);
  });
}

startServer();
