using Newtonsoft.Json;

namespace MoonTranslator
{
    public class TranslationEntry
    {
        [JsonProperty("file")]
        public string File { get; set; }

        [JsonProperty("label")]
        public string Label { get; set; }

        [JsonProperty("id")]
        public string Id { get; set; }

        [JsonProperty("text")]
        public string Text { get; set; }

        [JsonProperty("translation")]
        public string Translation { get; set; }
    }

    public class CompiledResources
    {
        public byte[] FontBlob;
        public byte[] TextBlob;
        public int OffsetThreshold;
    }
}