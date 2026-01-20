# Recording Scripts

These scripts provide the exact text to speak when recording audio samples for transcription testing. Each script corresponds to test cases in `../prompt-evaluation/test_cases.md`.

## Technical Terms - AWS

### Script A1 (TC001-TC005)
"Create a lambda function that processes s three events. Configure i am policy for easy two access to bed rock. Upload files to s three bucket using the a w s c l i. Launch an easy two instance in the default v p c. Deploy the cloud formation template to create the infrastructure."

## Technical Terms - Development

### Script D1 (TC006-TC010)
"Git add all files then git commit with message fix bug. Build the docker image and run the container on port eight thousand. Install the n p m dependencies and run the development server. Use cube c t l to deploy the application to the cluster. Test the rest a p i endpoint using curl or postman."

## Technical Terms - AI/ML

### Script M1 (TC011-TC015)
"Fine tune the l l m using our custom dataset. Implement rag with vector embeddings for document retrieval. Run inference on the trained model to get predictions. Generate embeddings for the text data using the transformer model. Train the neural network with back propagation and gradient descent."

## Filler Word Removal

### Script F1 (TC016-TC020)
"Um so I need to uh create a function that like processes the data. Basically um you know we need to uh implement this feature like right away. So um the lambda function uh basically needs to like process s three events you know. Well um I think we should uh you know use docker for this project. Like like the database um um needs to be uh you know optimized."

## Backtrack Corrections

### Script B1 (TC021-TC025)
"Create a function that returns true actually scratch that returns false. Use python no wait I mean use javascript actually scratch that use typescript. Deploy to production wait no deploy to staging first. Configure the load balancer actually I mean configure the api gateway. Install the dependencies using npm wait scratch that use yarn actually no use pnpm."

## Punctuation Conversion

### Script P1 (TC026-TC030)
"Create the function comma add error handling comma and return the result. Should we use redis for caching question mark. Install the package period then import it in your code period finally run the tests. First step install dependencies new line second step configure the environment new line third step run the application. What is the error question mark check the logs comma review the configuration comma and restart the service period."

## Edge Cases

### Script E1 (TC031-TC035)
"There their they're three different ways to write it. Set the port to eight zero eight zero and timeout to thirty seconds. Hey can you help me debug this issue with the api. So the function should um well it needs to validate the input and then. Import react from quote react quote and export default function."

### Script E2 (TC036-TC040)
"Use the j s o n dot parse method to convert the string. Configure the h t t p s endpoint for the a p i gateway. Schedule the deployment for tomorrow at two p m. Save the file to slash home slash user slash documents. Upgrade to node version eighteen dot twenty dot one."

## Recording Guidelines

1. **Natural Speech**: Speak at normal conversational pace
2. **Clear Pronunciation**: Articulate technical terms clearly
3. **Consistent Environment**: Record in quiet space with good microphone
4. **File Naming**: Use format `{category}_{script}_{take}.wav`
   - Example: `technical-aws_A1_01.wav`
5. **Multiple Takes**: Record 2-3 takes per script for variation testing

## Audio Specifications

- **Format**: WAV or FLAC (lossless)
- **Sample Rate**: 16kHz or 44.1kHz
- **Bit Depth**: 16-bit minimum
- **Channels**: Mono preferred
- **Duration**: 30-60 seconds per script