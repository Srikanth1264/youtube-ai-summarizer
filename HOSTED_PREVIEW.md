# Hosted friends preview

Render: deploy the private backend repository with the included Free Blueprint. Enter the Gemini key only in Render's secret environment setting, never in Git or browser code. Render provides the HTTPS backend URL. The allowed HTTPS frontend origin is the reserved ChatGPT Site. A separate friend access code protects all model-backed API calls; give it only to approved testers. Usage limits reset on service restart and are not a billing guarantee.

Sites: build the React app with VITE_PREVIEW_API set to the verified HTTPS Render origin, and deploy only the React source/build to Sites. Do not include backend secrets or the working directory. Check the Site audience and invite the intended friends rather than publishing broadly. Local React and Streamlit startup commands still work without hosting settings.

Before sharing: confirm an unsigned request cannot call the APIs, the React page can fetch captions from Render, text streams, clicking a timestamp seeks and highlights its source, and Start/Stop and audio work from the actual Sites origin. YouTube may block transcript lookups from a cloud host; test on the hosted service and do not report it working until it passes.
