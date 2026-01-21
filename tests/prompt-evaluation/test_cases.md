# Prompt Evaluation Test Cases

## Technical Terms - AWS

## TC001: AWS Lambda Function
- **Section**: dictionary
- **Category**: technical-terms
- **Input**: "create a lambda function that processes s three events"
- **Expected**: "Create a Lambda function that processes S3 events."
- **Notes**: Common AWS service names

## TC002: IAM Policy Configuration
- **Section**: dictionary
- **Category**: technical-terms
- **Input**: "configure i am policy for easy two access to bed rock"
- **Expected**: "Configure IAM policy for EC2 access to Bedrock."
- **Notes**: Multiple AWS services in one sentence

## TC003: S3 Bucket Operations
- **Section**: dictionary
- **Category**: technical-terms
- **Input**: "upload files to s three bucket using the a w s c l i"
- **Expected**: "Upload files to S3 bucket using the AWS CLI."
- **Notes**: CLI tool reference

## TC004: EC2 Instance Management
- **Section**: dictionary
- **Category**: technical-terms
- **Input**: "launch an easy two instance in the default v p c"
- **Expected**: "Launch an EC2 instance in the default VPC."
- **Notes**: Networking terminology

## TC005: CloudFormation Template
- **Section**: dictionary
- **Category**: technical-terms
- **Input**: "deploy the cloud formation template to create the infrastructure"
- **Expected**: "Deploy the CloudFormation template to create the infrastructure."
- **Notes**: Infrastructure as code

## Technical Terms - Development

## TC006: Git Commands
- **Section**: dictionary
- **Category**: technical-terms
- **Input**: "git add all files then git commit with message fix bug"
- **Expected**: "Git add all files. Then git commit with message \"fix bug\"."
- **Notes**: Version control commands - model correctly formats commit message

## TC007: Docker Container
- **Section**: dictionary
- **Category**: technical-terms
- **Input**: "build the docker image and run the container on port eight thousand"
- **Expected**: "Build the Docker image and run the container on port 8000."
- **Notes**: Containerization with port numbers

## TC008: NPM Package Management
- **Section**: dictionary
- **Category**: technical-terms
- **Input**: "install the n p m dependencies and run the development server"
- **Expected**: "Install the npm dependencies and run the development server."
- **Notes**: Package manager commands

## TC009: Kubernetes Deployment
- **Section**: dictionary
- **Category**: technical-terms
- **Input**: "use cube c t l to deploy the application to the cluster"
- **Expected**: "Use kubectl to deploy the application to the cluster."
- **Notes**: Container orchestration

## TC010: API Endpoint Testing
- **Section**: dictionary
- **Category**: technical-terms
- **Input**: "test the rest a p i endpoint using curl or postman"
- **Expected**: "Test the REST API endpoint using curl or Postman."
- **Notes**: API testing tools

## Technical Terms - AI/ML

## TC011: Large Language Model
- **Section**: dictionary
- **Category**: technical-terms
- **Input**: "fine tune the l l m using our custom dataset"
- **Expected**: "Fine-tune the LLM using our custom dataset."
- **Notes**: Machine learning terminology

## TC012: RAG Implementation
- **Section**: dictionary
- **Category**: technical-terms
- **Input**: "implement rag with vector embeddings for document retrieval"
- **Expected**: "Implement RAG with vector embeddings for document retrieval."
- **Notes**: Retrieval augmented generation

## TC013: Model Inference
- **Section**: dictionary
- **Category**: technical-terms
- **Input**: "run inference on the trained model to get predictions"
- **Expected**: "Run inference on the trained model to get predictions."
- **Notes**: Model deployment terminology

## TC014: Embedding Generation
- **Section**: dictionary
- **Category**: technical-terms
- **Input**: "generate embeddings for the text data using the transformer model"
- **Expected**: "Generate embeddings for the text data using the transformer model."
- **Notes**: Vector representation

## TC015: Neural Network Training
- **Section**: dictionary
- **Category**: technical-terms
- **Input**: "train the neural network with back propagation and gradient descent"
- **Expected**: "Train the neural network with backpropagation and gradient descent."
- **Notes**: Training algorithms

## Filler Word Removal

## TC016: Basic Filler Words
- **Section**: main
- **Category**: filler-removal
- **Input**: "um so I need to uh create a function that like processes the data"
- **Expected**: "I need to create a function that processes the data."
- **Notes**: Common filler words

## TC017: Multiple Fillers
- **Section**: main
- **Category**: filler-removal
- **Input**: "basically um you know we need to uh implement this feature like right away"
- **Expected**: "We need to implement this feature right away."
- **Notes**: Multiple filler types

## TC018: Filler with Technical Terms
- **Section**: main
- **Category**: filler-removal
- **Input**: "so um the lambda function uh basically needs to like process s three events you know"
- **Expected**: "The Lambda function needs to process S3 events."
- **Notes**: Fillers mixed with technical content

## TC019: Conversational Fillers
- **Section**: main
- **Category**: filler-removal
- **Input**: "well um I think we should uh you know use docker for this project"
- **Expected**: "I think we should use Docker for this project."
- **Notes**: Conversational speech patterns

## TC020: Repetitive Fillers
- **Section**: main
- **Category**: filler-removal
- **Input**: "like like the database um um needs to be uh you know optimized"
- **Expected**: "The database needs to be optimized."
- **Notes**: Repeated filler words

## Backtrack Corrections

## TC021: Simple Correction
- **Section**: advanced
- **Category**: backtrack
- **Input**: "create a function that returns true actually scratch that returns false"
- **Expected**: "Create a function that returns false."
- **Notes**: Basic correction pattern

## TC022: Multiple Corrections
- **Section**: advanced
- **Category**: backtrack
- **Input**: "use python no wait I mean use javascript actually scratch that use typescript"
- **Expected**: "Use TypeScript."
- **Notes**: Multiple correction attempts

## TC023: Partial Correction
- **Section**: advanced
- **Category**: backtrack
- **Input**: "deploy to production wait no deploy to staging first"
- **Expected**: "Deploy to staging first."
- **Notes**: Correcting destination

## TC024: Technical Correction
- **Section**: advanced
- **Category**: backtrack
- **Input**: "configure the load balancer actually I mean configure the api gateway"
- **Expected**: "Configure the API Gateway."
- **Notes**: Technical term correction

## TC025: Complex Backtrack
- **Section**: advanced
- **Category**: backtrack
- **Input**: "install the dependencies using npm wait scratch that use yarn actually no use pnpm"
- **Expected**: "Install the dependencies using pnpm."
- **Notes**: Multiple tool corrections

## Punctuation Conversion

## TC026: Basic Punctuation
- **Section**: main
- **Category**: punctuation
- **Input**: "create the function comma add error handling comma and return the result"
- **Expected**: "Create the function, add error handling, and return the result."
- **Notes**: Comma insertion

## TC027: Question Format
- **Section**: main
- **Category**: punctuation
- **Input**: "should we use redis for caching question mark"
- **Expected**: "Should we use Redis for caching?"
- **Notes**: Question mark with capitalization

## TC028: Multiple Sentences
- **Section**: main
- **Category**: punctuation
- **Input**: "install the package period then import it in your code period finally run the tests"
- **Expected**: "Install the package. Then import it in your code. Finally run the tests."
- **Notes**: Multiple periods with proper capitalization

## TC029: New Line Formatting
- **Section**: main
- **Category**: punctuation
- **Input**: "first step install dependencies new line second step configure the environment new line third step run the application"
- **Expected**: "First step install dependencies.
Second step configure the environment.
Third step run the application."
- **Notes**: Line breaks for lists

## TC030: Mixed Punctuation
- **Section**: main
- **Category**: punctuation
- **Input**: "what is the error question mark check the logs comma review the configuration comma and restart the service period"
- **Expected**: "What is the error? Check the logs, review the configuration, and restart the service."
- **Notes**: Multiple punctuation types

## Edge Cases

## TC031: Ambiguous Speech
- **Section**: main
- **Category**: edge-case
- **Input**: "there their they're three different ways to write it"
- **Expected**: "There, their, they're - three different ways to write it."
- **Notes**: Homophones requiring context

## TC032: Numbers and Code
- **Section**: main
- **Category**: edge-case
- **Input**: "set the port to eight zero eight zero and timeout to thirty seconds"
- **Expected**: "Set the port to 8080 and timeout to 30 seconds."
- **Notes**: Number formatting

## TC033: Conversational Input
- **Section**: main
- **Category**: edge-case
- **Input**: "hey can you help me debug this issue with the api"
- **Expected**: "Can you help me debug this issue with the API?"
- **Notes**: Casual conversation to formal text

## TC034: Incomplete Thoughts
- **Section**: main
- **Category**: edge-case
- **Input**: "so the function should um well it needs to validate the input and then"
- **Expected**: "The function should validate the input and then."
- **Notes**: Trailing incomplete sentence - still gets period

## TC035: Code Snippets
- **Section**: main
- **Category**: edge-case
- **Input**: "import react from quote react quote and export default function"
- **Expected**: "Import React from 'react' and export default function."
- **Notes**: Code with quoted strings

## TC036: Mixed Languages
- **Section**: main
- **Category**: edge-case
- **Input**: "use the j s o n dot parse method to convert the string"
- **Expected**: "Use the JSON.parse method to convert the string."
- **Notes**: Method names and technical syntax

## TC037: Acronym Variations
- **Section**: main
- **Category**: edge-case
- **Input**: "configure the h t t p s endpoint for the a p i gateway"
- **Expected**: "Configure the HTTPS endpoint for the API gateway."
- **Notes**: Protocol and service acronyms

## TC038: Time and Dates
- **Section**: main
- **Category**: edge-case
- **Input**: "schedule the deployment for tomorrow at two p m"
- **Expected**: "Schedule the deployment for tomorrow at 2 PM."
- **Notes**: Time formatting

## TC039: File Paths
- **Section**: main
- **Category**: edge-case
- **Input**: "save the file to slash home slash user slash documents"
- **Expected**: "Save the file to /home/user/documents."
- **Notes**: Unix path formatting

## TC040: Version Numbers
- **Section**: main
- **Category**: edge-case
- **Input**: "upgrade to node version eighteen dot twenty dot one"
- **Expected**: "Upgrade to Node version 18.20.1."
- **Notes**: Semantic versioning

## Code Dictation

## TC041: Variable Declaration
- **Section**: main
- **Category**: code-dictation
- **Input**: "const user name equals quote john quote"
- **Expected**: "const userName equals 'john'"
- **Notes**: JavaScript variable with quoted string - no period for code

## TC042: Function Call
- **Section**: main
- **Category**: code-dictation
- **Input**: "await fetch open paren quote slash api slash users quote close paren"
- **Expected**: "await fetch('/api/users')"
- **Notes**: Async function call with URL path - no period for code

## TC043: Arrow Function
- **Section**: main
- **Category**: code-dictation
- **Input**: "const handle click equals open paren close paren arrow open brace close brace"
- **Expected**: "const handleClick = () => {}"
- **Notes**: Arrow function syntax - no period for code

## TC044: Import Statement
- **Section**: dictionary
- **Category**: code-dictation
- **Input**: "import react from quote react quote"
- **Expected**: "import React from 'react'"
- **Notes**: ES6 import with proper React capitalization - no period for code

## Numbers & Measurements

## TC045: Currency USD
- **Section**: main
- **Category**: numbers
- **Input**: "the total cost is fifty dollars and ninety nine cents"
- **Expected**: "The total cost is $50.99."
- **Notes**: US currency formatting

## TC046: Percentages
- **Section**: main
- **Category**: numbers
- **Input**: "we achieved ninety five percent accuracy"
- **Expected**: "We achieved 95% accuracy."
- **Notes**: Percentage formatting

## TC047: Large Numbers
- **Section**: main
- **Category**: numbers
- **Input**: "the database has one million two hundred thousand records"
- **Expected**: "The database has 1,200,000 records."
- **Notes**: Large number with comma separators

## TC048: Decimal Numbers
- **Section**: main
- **Category**: numbers
- **Input**: "set the threshold to zero point seven five"
- **Expected**: "Set the threshold to 0.75."
- **Notes**: Decimal number formatting

## TC049: Thousands Abbreviation K
- **Section**: main
- **Category**: numbers
- **Input**: "we sold ten k apples last month"
- **Expected**: "We sold 10K apples last month."
- **Notes**: K abbreviation for thousands

## TC050: Millions Abbreviation M
- **Section**: main
- **Category**: numbers
- **Input**: "the platform has ten m users"
- **Expected**: "The platform has 10M users."
- **Notes**: M abbreviation for millions

## TC051: Billions Abbreviation B
- **Section**: main
- **Category**: numbers
- **Input**: "the company is valued at five b dollars"
- **Expected**: "The company is valued at $5B."
- **Notes**: B abbreviation for billions

## Real Usage Edge Cases

## TC052: URL Dictation
- **Section**: main
- **Category**: edge-case
- **Input**: "go to h t t p s colon slash slash github dot com slash user"
- **Expected**: "Go to https://github.com/user."
- **Notes**: Full URL with protocol

## TC053: AWS Region
- **Section**: dictionary
- **Category**: edge-case
- **Input**: "deploy the lambda function to us west two region"
- **Expected**: "Deploy the Lambda function to us-west-2 region."
- **Notes**: AWS region formatting with hyphens

## TC054: Environment Variable
- **Section**: main
- **Category**: edge-case
- **Input**: "set the env var node underscore env to production"
- **Expected**: "Set the env var NODE_ENV to production."
- **Notes**: Environment variable with underscore

## TC055: IP Address
- **Section**: main
- **Category**: edge-case
- **Input**: "connect to one nine two dot one six eight dot one dot one"
- **Expected**: "Connect to 192.168.1.1."
- **Notes**: IPv4 address formatting

## TC056: Port Number
- **Section**: main
- **Category**: edge-case
- **Input**: "the server is running on localhost colon three thousand"
- **Expected**: "The server is running on localhost:3000."
- **Notes**: Localhost with port number

## TC057: Mixed Technical Natural
- **Section**: dictionary
- **Category**: edge-case
- **Input**: "um so basically the s three bucket in us east one is full"
- **Expected**: "The S3 bucket in us-east-1 is full."
- **Notes**: Fillers + AWS services + region
