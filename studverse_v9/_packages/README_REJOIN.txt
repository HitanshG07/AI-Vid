1) Unzip every studverse_v9_engine_partNN.zip into the same folder (they hold studverse_v9/...).
2) Rejoin the split large files (Windows: copy /b a.001+a.002 out ; bash: cat a.0* > out):
studverse_v9/assets/custom_parts/clothes/1830s_frock_coat_unbuttoned.glb  <-  cat 1830s_frock_coat_unbuttoned.glb.0* > studverse_v9/assets/custom_parts/clothes/1830s_frock_coat_unbuttoned.glb   (2 pieces)
studverse_v9/assets/custom_parts/clothes/real_army_jacket.glb  <-  cat real_army_jacket.glb.0* > studverse_v9/assets/custom_parts/clothes/real_army_jacket.glb   (2 pieces)
studverse_v9/episodes/ep01_the_fence/output/final_ep01_the_fence.mp4  <-  cat final_ep01_the_fence.mp4.0* > studverse_v9/episodes/ep01_the_fence/output/final_ep01_the_fence.mp4   (3 pieces)
3) cd studverse_v9 && npm install && npx playwright install chromium
