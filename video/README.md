# Finna demo video (Remotion)

Setup (Node 18+):

    cd video && npm install
    npm run studio     # preview and scrub
    npm run build      # renders out/demo.mp4

Put raw recordings in `public/footage/` (git-ignored). Define cuts in
`src/segments.ts`: source file, in/out seconds, optional caption and speed.
Intro and outro cards are placeholders in `src/Demo.tsx`.
