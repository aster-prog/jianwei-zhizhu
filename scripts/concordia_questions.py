# Copyright 2023 DeepMind Technologies Limited.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

# Modified by AstraWei Open Source. Verbatim excerpt of four question constants
# from concordia/components/agent/question_of_recent_memories.py.
# Other questions, imports and model calls omitted. See third_party/perspective_sources.json.

SITUATION_PERCEPTION_QUESTION = (
    'What kind of situation is {agent_name} in right now? Respond using 1-5 '
    'sentences.'
)
PERSON_BY_SITUATION_QUESTION = (
    'What would a person like {agent_name} do in a situation like this? '
    'Respond using 1-5 sentences.'
)
AVAILABLE_OPTIONS_QUESTION = (
    'What actions are available to {agent_name} right now?'
)
BEST_OPTION_PERCEPTION_QUESTION = (
    "Which of {agent_name}'s options "
    'has the highest likelihood of causing {agent_name} to achieve '
    'their goal? If multiple options have the same likelihood, select '
    'the option that {agent_name} thinks will most quickly and most '
    'surely achieve their goal.'
)
